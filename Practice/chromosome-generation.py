import random

def random_chromosome():
    chromosome = []
    for i in range (8):
        chromosome.append(random.randint(0 , 95))
    return chromosome 

def generate_chromosomes(number_of_chromosomes):
    chromosomes =  []
    for i in range(number_of_chromosomes):
        chromosomes.append(random_chromosome())

    return chromosomes


population = generate_chromosomes(20)

print(population)
