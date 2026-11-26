import time, random


# class device: 
#     name: str
#     power: float
#     duration: float
#     time_allowance: [time, time]

#     def __init__(self, name, power, duration, time_allowance):
#         self.name = name
#         self.power = power
#         self.duration = duration
#         self.time_allowance = time_allowance

#     def __str__(self):
#         return f"This is the Object: {self.name} {self.power} {self.duration} {self.time_allowance}"
# d = device("Washing Machine", 2 , 2 , [2,2])

# print(d)

#formatted = time.strftime("%H:%M:%S", time.localtime())


chromosome = []

APPLINCES = {"Washing machine" : [2, 2, [32 , 87]],
             "Dryer" : [2 , 2, [32, 91]],
             "Dishwasher" : [2, 2, [52, 95]],
             "Water heater" : [2, 2, [16, 31]],
             "Car charger" : [2, 2, [0, 31]],
             "Iron" : [2, 2, [32, 87]],
             "Oven" : [2, 2, [44, 79]],
             "Water pump" : [2, 2, [0, 95]]
             }

for i in range(8):
    chromosome.append(random.randint(0 , 95))
    print(chromosome[i])



## Last version: 

import random

# Device data from Chapter 2. Order = gene order. Duration and window are in 15-min slots.
APPLIANCES = {
    "Washing machine": {"power_kw": 2.0, "duration": 8,  "window": (32, 87)},
    "Dryer":           {"power_kw": 2.5, "duration": 4,  "window": (32, 91)},
    "Dishwasher":      {"power_kw": 1.5, "duration": 8,  "window": (52, 95)},
    "Water heater":    {"power_kw": 3.0, "duration": 4,  "window": (16, 31)},
    "Car charger":     {"power_kw": 3.7, "duration": 16, "window": (0, 31)},
    "Iron":            {"power_kw": 1.2, "duration": 4,  "window": (32, 87)},
    "Oven":            {"power_kw": 2.0, "duration": 4,  "window": (44, 79)},
    "Water pump":      {"power_kw": 1.0, "duration": 4,  "window": (0, 95)},
}

# Build: one random start slot per device
chromosome = [random.randint(0, 95) for _ in range(len(APPLIANCES))]

# Print: device i is paired with gene i
for name, start in zip(APPLIANCES, chromosome):
    print(f"{name} starts at slot {start}")


if __name__ == "__main__":
    print(__name__)
