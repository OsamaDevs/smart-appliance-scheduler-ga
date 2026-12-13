"""Smart home appliance scheduling with a hand-written Genetic Algorithm.

CS3501 Intro to AI term project, Track A, domain A1.

The day is split into 96 quarter-hour slots. A solution (chromosome) is a
list of 8 integers, one per appliance, and each integer (0-95) is the slot
in which that appliance starts. The GA searches for the schedule with the
lowest electricity cost that respects the house load limit and each
appliance's allowed time window.

Usage:
    python smart_home_ga.py                # one run: schedule, plots, log
    python smart_home_ga.py --seed 3       # one run with another seed
    python smart_home_ga.py --test         # hand-calculated test cases
    python smart_home_ga.py --experiments  # tuning, 10 seeds, brute force

No GA library is used (no DEAP, no PyGAD). Only the standard library and
matplotlib for the plots.
"""

import argparse
import itertools
import math
import os
import random
import time

# ---------------------------------------------------------------------------
# 1. Data and settings
# ---------------------------------------------------------------------------

SLOTS = 96            # quarter-hour slots in one day
DT = 0.25             # hours per slot
MAX_LOAD = 6.0        # kW, house limit at any moment
BASE_LOAD = 0.8       # kW, fridge and other always-on devices
LAMBDA_LOAD = 10.0    # penalty weight per kW above MAX_LOAD per slot
LAMBDA_WINDOW = 10.0  # penalty weight per slot outside the allowed window

VERBOSE = True        # print and save the per-generation trace log
OUTPUT_DIR = "results"

# Gene i of a chromosome belongs to APPLIANCES[i].
# duration is in slots; window is (earliest start slot, latest end slot),
# so a slot t is allowed when window[0] <= t < window[1].
APPLIANCES = [
    {"name": "Washing machine", "power": 2.0, "duration": 8,
     "window": (32, 88)},    # 08:00-22:00, 2 h
    {"name": "Dryer", "power": 2.5, "duration": 4,
     "window": (32, 92)},    # 08:00-23:00, 1 h
    {"name": "Dishwasher", "power": 1.5, "duration": 8,
     "window": (52, 96)},    # 13:00-24:00, 2 h
    {"name": "Water heater", "power": 3.0, "duration": 4,
     "window": (16, 32)},    # 04:00-08:00, 1 h
    {"name": "Car charger", "power": 3.7, "duration": 16,
     "window": (0, 32)},     # 00:00-08:00, 4 h
    {"name": "Iron", "power": 1.2, "duration": 4,
     "window": (32, 88)},    # 08:00-22:00, 1 h
    {"name": "Oven", "power": 2.0, "duration": 4,
     "window": (44, 80)},    # 11:00-20:00, 1 h
    {"name": "Water pump", "power": 1.0, "duration": 4,
     "window": (0, 96)},     # 00:00-24:00, 1 h
]


def build_tariff():
    """Return the simulated price (SAR/kWh) for each of the 96 slots."""
    tariff = []
    for t in range(SLOTS):
        hour = t * DT
        if hour < 6:
            price = 0.10
        elif hour < 12:
            price = 0.18
        elif hour < 17:
            price = 0.32
        elif hour < 22:
            price = 0.22
        else:
            price = 0.12
        tariff.append(price)
    return tariff


def build_solar(peak=3.0):
    """Return the simulated solar power (kW) for each of the 96 slots.

    Zero before 06:00 and after 18:00, a sine curve in between that
    reaches `peak` at 12:00.
    """
    solar = []
    for t in range(SLOTS):
        hour = t * DT
        if 6 <= hour <= 18:
            solar.append(peak * math.sin(math.pi * (hour - 6) / 12))
        else:
            solar.append(0.0)
    return solar


TARIFF = build_tariff()
SOLAR = build_solar()


def slot_to_time(slot):
    """Convert a slot number (0-96) to an 'HH:MM' string."""
    slot = slot % SLOTS if slot != SLOTS else slot
    return f"{slot // 4:02d}:{(slot % 4) * 15:02d}"


# ---------------------------------------------------------------------------
# 2. The problem model: HomeScheduler
# ---------------------------------------------------------------------------

class HomeScheduler:
    """Turn a chromosome into a schedule and score it.

    The only thing the GA needs from this class is fitness(chromosome).
    """

    def __init__(self, appliances=None, tariff=None, solar=None,
                 base_load=BASE_LOAD, max_load=MAX_LOAD,
                 lambda_load=LAMBDA_LOAD, lambda_window=LAMBDA_WINDOW):
        """Store the problem data. Defaults are the project's numbers."""
        self.appliances = appliances if appliances is not None else APPLIANCES
        self.tariff = tariff if tariff is not None else TARIFF
        self.solar = solar if solar is not None else SOLAR
        self.base_load = base_load
        self.max_load = max_load
        self.lambda_load = lambda_load
        self.lambda_window = lambda_window
        self.evaluations = 0

    def decode(self, chromosome):
        """Return a list of (name, start_slot, end_slot) for each appliance.

        end_slot is exclusive and may be above 95; slots wrap around
        midnight (slot 96 is slot 0 of the same modelled day).
        """
        schedule = []
        for gene, app in zip(chromosome, self.appliances):
            schedule.append((app["name"], gene, gene + app["duration"]))
        return schedule

    def running_slots(self, start, duration):
        """Return the slots an appliance occupies, wrapping at midnight."""
        return [(start + k) % SLOTS for k in range(duration)]

    def load_profile(self, chromosome):
        """Return the house load L(t) in kW for every slot."""
        load = [self.base_load] * SLOTS
        for gene, app in zip(chromosome, self.appliances):
            for t in self.running_slots(gene, app["duration"]):
                load[t] += app["power"]
        return load

    def cost(self, chromosome, load=None):
        """Electricity bill: sum of p(t) * max(0, L(t) - S(t)) * dt."""
        if load is None:
            load = self.load_profile(chromosome)
        total = 0.0
        for t in range(SLOTS):
            grid = load[t] - self.solar[t]
            if grid > 0:
                total += self.tariff[t] * grid * DT
        return total

    def load_penalty(self, chromosome, load=None):
        """lambda1 * sum over slots of the kW above the house limit."""
        if load is None:
            load = self.load_profile(chromosome)
        excess = 0.0
        for t in range(SLOTS):
            if load[t] > self.max_load:
                excess += load[t] - self.max_load
        return self.lambda_load * excess

    def slots_outside_window(self, chromosome):
        """Return out_i: slots each appliance runs outside its window."""
        outside = []
        for gene, app in zip(chromosome, self.appliances):
            low, high = app["window"]
            count = 0
            for t in self.running_slots(gene, app["duration"]):
                if t < low or t >= high:
                    count += 1
            outside.append(count)
        return outside

    def window_penalty(self, chromosome):
        """lambda2 * total number of slots run outside allowed windows."""
        return self.lambda_window * sum(self.slots_outside_window(chromosome))

    def penalties(self, chromosome, load=None):
        """Return (load penalty, window penalty)."""
        if load is None:
            load = self.load_profile(chromosome)
        return (self.load_penalty(chromosome, load),
                self.window_penalty(chromosome))

    def fitness(self, chromosome):
        """Score a schedule: 1 / (1 + cost + penalties). Higher is better."""
        self.evaluations += 1
        load = self.load_profile(chromosome)
        p_load, p_window = self.penalties(chromosome, load)
        return 1.0 / (1.0 + self.cost(chromosome, load) + p_load + p_window)

    def is_feasible(self, chromosome):
        """True when no rule is broken (both penalties are zero)."""
        p_load, p_window = self.penalties(chromosome)
        return p_load == 0 and p_window == 0


# ---------------------------------------------------------------------------
# 3. The search engine: GeneticAlgorithm
# ---------------------------------------------------------------------------

class GeneticAlgorithm:
    """A generational GA for integer-vector chromosomes."""

    def __init__(self, fitness, n_genes, gene_max=SLOTS - 1,
                 pop_size=200, generations=300, patience=50,
                 tournament_k=3, crossover_rate=0.9,
                 crossover_type="uniform", mutation_rate=0.3,
                 mutation_step=4, elite=2, log=None):
        """Store the settings.

        fitness: function chromosome -> float (higher is better).
        The defaults are the final settings chosen by tune_parameters();
        the plan's starting point was pop_size=100, mutation_rate=1/8.
        log is an optional function that receives text lines.
        """
        self.fitness = fitness
        self.n_genes = n_genes
        self.gene_max = gene_max
        self.pop_size = pop_size
        self.generations = generations
        self.patience = patience
        self.tournament_k = tournament_k
        self.crossover_rate = crossover_rate
        self.crossover_type = crossover_type
        self.mutation_rate = mutation_rate
        self.mutation_step = mutation_step
        self.elite = elite
        self.log = log

    def random_chromosome(self):
        """Return one chromosome with a random start slot per gene."""
        return [random.randint(0, self.gene_max) for _ in range(self.n_genes)]

    def init_population(self, size):
        """Return the first generation: `size` random chromosomes."""
        return [self.random_chromosome() for _ in range(size)]

    def tournament_select(self, population, scores, k=None):
        """Pick k random individuals and return a copy of the best one."""
        k = k if k is not None else self.tournament_k
        best = random.randrange(len(population))
        for _ in range(k - 1):
            rival = random.randrange(len(population))
            if scores[rival] > scores[best]:
                best = rival
        return population[best][:]

    def crossover(self, parent1, parent2):
        """Combine two parents into two children.

        uniform: every gene comes from either parent with probability 0.5.
        one_point: genes before a random cut from one parent, after it
        from the other.
        With probability 1 - crossover_rate the parents are copied.
        """
        if random.random() >= self.crossover_rate:
            return parent1[:], parent2[:]
        if self.crossover_type == "one_point":
            cut = random.randint(1, self.n_genes - 1)
            return (parent1[:cut] + parent2[cut:],
                    parent2[:cut] + parent1[cut:])
        child1, child2 = [], []
        for g1, g2 in zip(parent1, parent2):
            if random.random() < 0.5:
                child1.append(g1)
                child2.append(g2)
            else:
                child1.append(g2)
                child2.append(g1)
        return child1, child2

    def mutate(self, chromosome, rate=None):
        """Shift each gene by up to +/- mutation_step slots with prob. rate.

        The result is clamped to 0..gene_max so no gene leaves the day.
        """
        rate = rate if rate is not None else self.mutation_rate
        for i in range(len(chromosome)):
            if random.random() < rate:
                step = 0
                while step == 0:
                    step = random.randint(-self.mutation_step,
                                          self.mutation_step)
                chromosome[i] = min(self.gene_max,
                                    max(0, chromosome[i] + step))
        return chromosome

    def run(self):
        """Evolve the population and return (best, best_score, history).

        history is a dict of lists: 'best' and 'avg' fitness per generation.
        Stops after `generations` or `patience` generations without
        improvement of the best score.
        """
        population = self.init_population(self.pop_size)
        scores = [self.fitness(c) for c in population]
        history = {"best": [], "avg": []}
        best_score = -1.0
        best = None
        stale = 0

        for gen in range(self.generations):
            # Record this generation.
            gen_best = max(range(len(population)), key=lambda i: scores[i])
            avg = sum(scores) / len(scores)
            history["best"].append(scores[gen_best])
            history["avg"].append(avg)
            if scores[gen_best] > best_score:
                best_score = scores[gen_best]
                best = population[gen_best][:]
                stale = 0
            else:
                stale += 1
            if self.log:
                self.log(f"gen {gen:3d}  best {scores[gen_best]:.6f}  "
                         f"avg {avg:.6f}  chromosome {population[gen_best]}")
            if stale >= self.patience:
                if self.log:
                    self.log(f"stop: no improvement for {self.patience} "
                             f"generations")
                break

            # Elitism: the best `elite` individuals pass unchanged.
            ranked = sorted(range(len(population)),
                            key=lambda i: scores[i], reverse=True)
            next_pop = [population[i][:] for i in ranked[:self.elite]]

            # Fill the rest with children.
            while len(next_pop) < self.pop_size:
                p1 = self.tournament_select(population, scores)
                p2 = self.tournament_select(population, scores)
                c1, c2 = self.crossover(p1, p2)
                next_pop.append(self.mutate(c1))
                if len(next_pop) < self.pop_size:
                    next_pop.append(self.mutate(c2))

            population = next_pop
            scores = [self.fitness(c) for c in population]

        return best, best_score, history


# ---------------------------------------------------------------------------
# 4. Reports and plots
# ---------------------------------------------------------------------------

class TraceLog:
    """Collect log lines, print them when VERBOSE, and save to a file."""

    def __init__(self, verbose=VERBOSE):
        """Start an empty log."""
        self.verbose = verbose
        self.lines = []

    def __call__(self, line):
        """Add one line."""
        self.lines.append(line)
        if self.verbose:
            print(line)

    def save(self, path):
        """Write all lines to `path`."""
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.lines) + "\n")


def print_schedule(scheduler, chromosome):
    """Print a table: appliance, start, end, power, slots outside window."""
    outside = scheduler.slots_outside_window(chromosome)
    load = scheduler.load_profile(chromosome)
    print(f"{'Appliance':<16}{'Start':>7}{'End':>7}{'kW':>6}"
          f"{'Allowed':>15}{'Out':>5}")
    print("-" * 56)
    rows = sorted(zip(scheduler.decode(chromosome), scheduler.appliances,
                      outside), key=lambda r: r[0][1])
    for (name, start, end), app, out in rows:
        low, high = app["window"]
        allowed = f"{slot_to_time(low)}-{slot_to_time(high)}"
        print(f"{name:<16}{slot_to_time(start):>7}{slot_to_time(end):>7}"
              f"{app['power']:>6.1f}{allowed:>15}{out:>5}")
    print("-" * 56)
    p_load, p_window = scheduler.penalties(chromosome, load)
    print(f"Cost: {scheduler.cost(chromosome, load):.4f} SAR   "
          f"Load penalty: {p_load:.2f}   Window penalty: {p_window:.2f}   "
          f"Peak load: {max(load):.2f} kW")


def plot_convergence(history, path, title="GA convergence"):
    """Save a line plot of best and average fitness per generation."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 4.5))
    gens = range(len(history["best"]))
    ax.plot(gens, history["best"], label="Best fitness", linewidth=2)
    ax.plot(gens, history["avg"], label="Average fitness", linewidth=1.5)
    ax.set_xlabel("Generation")
    ax.set_ylabel("Fitness = 1 / (1 + cost + penalties)")
    ax.set_title(title)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_schedule(scheduler, chromosome, path, title="Best schedule"):
    """Save a two-panel figure: appliance timeline and house load."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    hours = [t * DT for t in range(SLOTS)]
    load = scheduler.load_profile(chromosome)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 7), sharex=True,
                                   gridspec_kw={"height_ratios": [3, 2]})
    names = [a["name"] for a in scheduler.appliances]
    for i, (gene, app) in enumerate(zip(chromosome, scheduler.appliances)):
        low, high = app["window"]
        y = len(names) - 1 - i
        ax1.barh(y, (high - low) * DT, left=low * DT, height=0.6,
                 color="#e8e6e0", edgecolor="#bbbbbb")
        for t in scheduler.running_slots(gene, app["duration"]):
            colour = "#3b6fb6" if low <= t < high else "#c0392b"
            ax1.barh(y, DT, left=t * DT, height=0.6, color=colour)
    ax1.set_yticks(range(len(names)))
    ax1.set_yticklabels(list(reversed(names)))
    ax1.set_title(title + " (grey = allowed window, blue = running)")
    ax1.grid(axis="x", alpha=0.3)

    ax2.step(hours, load, where="post", label="House load L(t)",
             linewidth=2)
    ax2.plot(hours, scheduler.solar, "--", label="Solar S(t)")
    ax2.axhline(scheduler.max_load, color="#c0392b", linestyle=":",
                label="Max load 6 kW")
    ax2.axvspan(12, 17, color="#f5d9a8", alpha=0.4,
                label="Peak price 12-17")
    ax2.set_xlabel("Hour of day")
    ax2.set_ylabel("kW")
    ax2.set_xticks(range(0, 25, 3))
    ax2.set_xlim(0, 24)
    ax2.grid(alpha=0.3)
    ax2.legend(loc="upper right", fontsize=8)
    ax2.set_ylim(0, 7.5)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_seeds(results, path):
    """Save a bar chart of the best cost found by each seed."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 3.8))
    seeds = [r["seed"] for r in results]
    costs = [r["cost"] for r in results]
    ax.bar([str(s) for s in seeds], costs, color="#3b6fb6")
    mean = sum(costs) / len(costs)
    ax.axhline(mean, color="#c0392b", linestyle="--",
               label=f"Mean {mean:.4f} SAR")
    ax.set_ylim(min(costs) * 0.98, max(costs) * 1.01)
    ax.set_xlabel("Seed")
    ax.set_ylabel("Best daily cost (SAR)")
    ax.set_title("Best cost found in 10 runs with different seeds")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# 5. Experiments
# ---------------------------------------------------------------------------

def run_once(seed, settings=None, scheduler=None, log=None):
    """Run the GA once with a seed; return a result dict."""
    random.seed(seed)
    scheduler = scheduler or HomeScheduler()
    settings = settings or {}
    ga = GeneticAlgorithm(scheduler.fitness, len(scheduler.appliances),
                          log=log, **settings)
    start = time.perf_counter()
    best, score, history = ga.run()
    seconds = time.perf_counter() - start
    return {"seed": seed, "best": best, "fitness": score,
            "cost": scheduler.cost(best),
            "feasible": scheduler.is_feasible(best),
            "generations": len(history["best"]),
            "history": history, "seconds": seconds,
            "evaluations": scheduler.evaluations}


def run_seeds(n=10, settings=None):
    """Run the GA with seeds 0..n-1 and print a summary table."""
    results = [run_once(seed, settings) for seed in range(n)]
    print(f"{'Seed':>4}{'Fitness':>11}{'Cost SAR':>10}{'Gens':>6}"
          f"{'Feasible':>10}{'Time s':>8}")
    for r in results:
        print(f"{r['seed']:>4}{r['fitness']:>11.6f}{r['cost']:>10.4f}"
              f"{r['generations']:>6}{str(r['feasible']):>10}"
              f"{r['seconds']:>8.2f}")
    costs = [r["cost"] for r in results]
    print(f"Mean cost {sum(costs) / n:.4f}, best {min(costs):.4f}, "
          f"worst {max(costs):.4f}, all feasible: "
          f"{all(r['feasible'] for r in results)}")
    return results


def tune_parameters(seeds=5):
    """Change one setting at a time and report the mean result."""
    base = {"pop_size": 100, "mutation_rate": 1 / 8}   # plan's start
    experiments = [
        ("Start (pop 100, mut 1/8, uniform)", {}),
        ("Population 20", {"pop_size": 20}),
        ("Population 50", {"pop_size": 50}),
        ("Population 200", {"pop_size": 200}),
        ("Mutation rate 0 (no mutation)", {"mutation_rate": 0.0}),
        ("Mutation rate 0.05", {"mutation_rate": 0.05}),
        ("Mutation rate 0.3", {"mutation_rate": 0.3}),
        ("One-point crossover", {"crossover_type": "one_point"}),
        ("No elitism", {"elite": 0}),
        ("Tournament k = 2", {"tournament_k": 2}),
        ("Tournament k = 5", {"tournament_k": 5}),
        ("Final (pop 200, mut 0.3)", {"pop_size": 200,
                                      "mutation_rate": 0.3}),
    ]
    rows = []
    print(f"{'Experiment':<40}{'Mean cost':>10}{'Best':>9}{'Worst':>9}"
          f"{'Gens':>7}{'Feasible':>10}")
    for label, change in experiments:
        settings = dict(base, **change)
        results = [run_once(s, settings) for s in range(seeds)]
        costs = [r["cost"] for r in results]
        row = {"label": label,
               "mean": sum(costs) / seeds, "best": min(costs),
               "worst": max(costs),
               "gens": sum(r["generations"] for r in results) / seeds,
               "feasible": sum(r["feasible"] for r in results)}
        rows.append(row)
        print(f"{label:<40}{row['mean']:>10.4f}{row['best']:>9.4f}"
              f"{row['worst']:>9.4f}{row['gens']:>7.1f}"
              f"{row['feasible']:>7}/{seeds}")
    return rows


def naive_schedule(scheduler):
    """Each appliance starts as soon as its window opens (no planning)."""
    return [app["window"][0] for app in scheduler.appliances]


def brute_force(scheduler):
    """Try every schedule for a small problem; return (best, fitness)."""
    best, best_score = None, -1.0
    n = len(scheduler.appliances)
    for chromosome in itertools.product(range(SLOTS), repeat=n):
        score = scheduler.fitness(chromosome)
        if score > best_score:
            best, best_score = list(chromosome), score
    return best, best_score


def compare_with_brute_force(seeds=5):
    """Check the GA against exhaustive search on 3 appliances."""
    small = HomeScheduler(appliances=APPLIANCES[:3])
    start = time.perf_counter()
    bf_best, bf_score = brute_force(small)
    bf_time = time.perf_counter() - start
    bf_evals = small.evaluations
    print(f"Brute force: {SLOTS ** 3:,} schedules, {bf_time:.1f} s, "
          f"best {bf_best}, cost {small.cost(bf_best):.4f}, "
          f"fitness {bf_score:.6f}")

    ga_rows = []
    for seed in range(seeds):
        sched = HomeScheduler(appliances=APPLIANCES[:3])
        r = run_once(seed, scheduler=sched)
        ga_rows.append(r)
        same = abs(r["fitness"] - bf_score) < 1e-12
        print(f"GA seed {seed}: best {r['best']}, cost {r['cost']:.4f}, "
              f"{r['evaluations']:,} evaluations, {r['seconds']:.2f} s, "
              f"optimal: {same}")
    return {"bf_best": bf_best, "bf_score": bf_score,
            "bf_cost": small.cost(bf_best), "bf_time": bf_time,
            "bf_evals": bf_evals, "ga": ga_rows}


# ---------------------------------------------------------------------------
# 6. Tests (cases calculated by hand)
# ---------------------------------------------------------------------------

def run_tests():
    """Check cost, penalties and fitness against hand-calculated cases.

    To keep the arithmetic easy by hand, the tests use no solar and no
    base load, and a flat tariff where it does not matter.
    """
    no_sun = [0.0] * SLOTS
    pump = [APPLIANCES[7]]               # 1.0 kW, 4 slots, any time

    # Case 1: water pump at 00:00, price 0.10.
    # cost = 1.0 kW * 1 h * 0.10 = 0.10 SAR, no penalties.
    s = HomeScheduler(appliances=pump, solar=no_sun, base_load=0.0)
    assert s.load_profile([0])[:5] == [1.0, 1.0, 1.0, 1.0, 0.0]
    assert abs(s.cost([0]) - 0.10) < 1e-9
    assert s.penalties([0]) == (0.0, 0.0)
    assert abs(s.fitness([0]) - 1 / 1.10) < 1e-9

    # Case 2: car charger (3.7 kW) and water heater (3.0 kW) both at slot
    # 16 (04:00). Load = 6.7 kW for 4 slots -> 0.7 kW over the limit
    # in each, total excess 2.8 -> load penalty 10 * 2.8 = 28.
    # Heater inside its window (16-32). Charger runs 16..31, inside 0-32.
    # cost = 6.7 * 4 slots * 0.25 h * 0.10 (04:00-05:00)
    #      + 3.7 * 12 slots * 0.25 h * (4 slots at 0.10, 8 at 0.18)
    #      = 0.67 + 3.7*0.25*(4*0.10 + 8*0.18) = 0.67 + 1.702 = 2.372
    two = [APPLIANCES[4], APPLIANCES[3]]
    s = HomeScheduler(appliances=two, solar=no_sun, base_load=0.0)
    assert abs(s.load_penalty([16, 16]) - 28.0) < 1e-9
    assert s.window_penalty([16, 16]) == 0.0
    assert abs(s.cost([16, 16]) - 2.372) < 1e-9
    assert abs(s.fitness([16, 16]) - 1 / (1 + 2.372 + 28)) < 1e-9

    # Case 3: oven (window 44-80) started at slot 78 (19:30) runs
    # 78, 79, 80, 81 -> 2 slots outside -> window penalty 10 * 2 = 20.
    # Flat tariff 0.20: cost = 2.0 kW * 1 h * 0.20 = 0.40.
    oven = [APPLIANCES[6]]
    s = HomeScheduler(appliances=oven, solar=no_sun, base_load=0.0,
                      tariff=[0.20] * SLOTS)
    assert s.slots_outside_window([78]) == [2]
    assert s.window_penalty([78]) == 20.0
    assert abs(s.cost([78]) - 0.40) < 1e-9
    assert abs(s.fitness([78]) - 1 / 21.40) < 1e-9

    # Wrap-around: the pump at slot 94 runs 94, 95, 0, 1.
    s = HomeScheduler(appliances=pump, solar=no_sun, base_load=0.0)
    load = s.load_profile([94])
    assert load[94] == load[95] == load[0] == load[1] == 1.0

    # GA operators keep genes in range and children have 8 genes.
    random.seed(1)
    ga = GeneticAlgorithm(lambda c: 0.0, 8)
    for _ in range(1000):
        a, b = ga.random_chromosome(), ga.random_chromosome()
        c1, c2 = ga.crossover(a, b)
        assert len(c1) == len(c2) == 8
        ga.mutate(c1, rate=1.0)
        assert all(0 <= g <= 95 for g in c1)

    # Tournament selection prefers a much better individual.
    pop = [[0] * 8 for _ in range(20)]
    scores = [0.1] * 20
    scores[7] = 0.9
    pop[7] = [7] * 8
    wins = sum(ga.tournament_select(pop, scores, k=3) == [7] * 8
               for _ in range(2000))
    assert 0.10 < wins / 2000 < 0.20   # theory: 1 - (19/20)^3 = 0.143

    print("All tests passed.")


# ---------------------------------------------------------------------------
# 7. main
# ---------------------------------------------------------------------------

def main():
    """Parse the command line and run the chosen mode."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--test", action="store_true",
                        help="run the hand-calculated test cases")
    parser.add_argument("--experiments", action="store_true",
                        help="tuning table, 10 seeds and brute force")
    parser.add_argument("--quiet", action="store_true",
                        help="do not print the per-generation log")
    args = parser.parse_args()

    if args.test:
        run_tests()
        return

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    if args.experiments:
        sched = HomeScheduler()
        naive = naive_schedule(sched)
        print("== Naive schedule (start when the window opens) ==")
        print_schedule(sched, naive)
        print("\n== Parameter tuning (5 seeds each) ==")
        tune_parameters()
        print("\n== 10 seeds with the final settings ==")
        results = run_seeds(10)
        plot_seeds(results, os.path.join(OUTPUT_DIR, "seeds.png"))
        print("\n== Brute force vs GA on 3 appliances ==")
        compare_with_brute_force()
        return

    log = TraceLog(verbose=VERBOSE and not args.quiet)
    scheduler = HomeScheduler()
    result = run_once(args.seed, scheduler=scheduler, log=log)
    log.save(os.path.join(OUTPUT_DIR, "trace_log.txt"))

    print()
    print_schedule(scheduler, result["best"])
    print(f"Best chromosome: {result['best']}")
    print(f"Fitness {result['fitness']:.6f} after {result['generations']} "
          f"generations, {result['evaluations']:,} evaluations, "
          f"{result['seconds']:.2f} s")
    plot_convergence(result["history"],
                     os.path.join(OUTPUT_DIR, "convergence.png"),
                     f"GA convergence (seed {args.seed})")
    plot_schedule(scheduler, result["best"],
                  os.path.join(OUTPUT_DIR, "schedule.png"))
    print(f"Saved plots and trace_log.txt in ./{OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
