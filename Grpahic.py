# import matplotlib.pyplot as plt

# t_amount = 30
# a = 200
# b = 0
# a_Percent = 10
# b_Percent = 20

# time = [0]
# ay = [a]
# by = [b]

# a_push = [a]
# b_push = [b]

# for t in range(1, t_amount + 1):
#     time.append(t)

#     a_push.append(ay[t-1] * a_Percent * 0.01)
#     b_push.append(by[t-1] * b_Percent * 0.01)
#     ay.append(ay[t-1] - a_push[t] + b_push[t])
#     by.append(by[t-1] - b_push[t] + a_push[t])

# print(f"ay {ay}")
# print(f"by {by}")

# Darkmode
# print(a_push)
# plt.rcParams['figure.facecolor'] = 'black'
# plt.rcParams['axes.facecolor'] = 'black'
# plt.style.use('dark_background')
# plt.style.use({
#     'axes.facecolor': '#1a1a1a',
#     'axes.edgecolor': 'gray',
#     'axes.labelcolor': 'white',
#     'text.color': 'white',
#     'xtick.color': 'tab:blue',
#     'ytick.color': 'tab:blue',
#     'grid.color': 'gray',
#     'figure.facecolor': '#1a1a1a',
#     'figure.edgecolor': '#1a1a1a',
#     'savefig.facecolor': '#1a1a1a',
#     'savefig.edgecolor': '#1a1a1a',
# })

# plt.plot(time, ay, label = "A")
# plt.plot(time, by, label = "B")
# plt.xlabel('Time in Minutes')
# plt.ylabel('Number of Molecules')
# plt.title('Balance Reactions')
# plt.show()

def getA():
    return float(200)

def getB():
    return float(0)

def getPercentA():
    return 0.1

def getPercentB():
    return 0.2

import matplotlib.pyplot as plt

row = 100
A = getA()
B = getB()
APercent = getPercentA()
BPercent = getPercentB()

Time = [0]
AY = [A]
BY = [B]

APush = [A]
BPush = [B]

for t in range(1, row + 1):
    Time.append(t)
    APush.append(AY[t - 1] * APercent)
    BPush.append(BY[t - 1] * BPercent)
    AY.append(AY[t - 1] - APush[t] + BPush[t])
    BY.append(BY[t - 1] - BPush[t] + APush[t])

plt.plot(Time, AY, label = "A")
plt.plot(Time, BY, label = "B")
plt.xlabel('Time in Minutes')
plt.ylabel('Number of Molecules')
plt.title('Balance Reactions')
plt.show()
