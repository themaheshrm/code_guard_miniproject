"""Fixtures for the large-starter-file case: a ~140-line template whose helpers use the same constructs
(loops over ranges, accumulators, comparisons) as a short student solution, so normalised token runs overlap."""

LARGE_STARTER = '''import sys
from collections import defaultdict, deque


def read_int():
    """Read a single integer."""
    return int(sys.stdin.readline())


def read_ints():
    """Read a line of integers."""
    return list(map(int, sys.stdin.readline().split()))


def read_grid(rows):
    """Read `rows` lines of characters."""
    grid = []
    for _ in range(rows):
        grid.append(list(sys.stdin.readline().strip()))
    return grid


def prefix_sums(values):
    """prefix[i] = sum of the first i values."""
    prefix = [0] * (len(values) + 1)
    for i in range(len(values)):
        prefix[i + 1] = prefix[i] + values[i]
    return prefix


def range_sum(prefix, left, right):
    return prefix[right + 1] - prefix[left]


def max_of(values):
    best = values[0]
    for i in range(1, len(values)):
        if values[i] > best:
            best = values[i]
    return best


def min_of(values):
    best = values[0]
    for i in range(1, len(values)):
        if values[i] < best:
            best = values[i]
    return best


def count_equal(values, target):
    count = 0
    for i in range(len(values)):
        if values[i] == target:
            count += 1
    return count


def gcd(a, b):
    while b:
        a, b = b, a % b
    return a


def is_prime(n):
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True


def build_graph(n, edges):
    graph = defaultdict(list)
    for u, v in edges:
        graph[u].append(v)
        graph[v].append(u)
    return graph


def bfs(graph, start, n):
    dist = [-1] * n
    dist[start] = 0
    queue = deque([start])
    while queue:
        node = queue.popleft()
        for nxt in graph[node]:
            if dist[nxt] == -1:
                dist[nxt] = dist[node] + 1
                queue.append(nxt)
    return dist


def binary_search(values, target):
    lo, hi = 0, len(values) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if values[mid] == target:
            return mid
        if values[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1


def print_list(values):
    sys.stdout.write(" ".join(map(str, values)) + "\\n")


def solve(n, values):
    # TODO: write your solution here
    return 0


def main():
    t = read_int()
    for _ in range(t):
        n = read_int()
        values = read_ints()
        print(solve(n, values))


if __name__ == "__main__":
    main()
'''

TODO = "    # TODO: write your solution here\n    return 0\n"

# Student A's own short solution: longest run of strictly increasing values.
SOLUTION_A = """    longest = 1
    current = 1
    for i in range(1, n):
        if values[i] > values[i - 1]:
            current += 1
            if current > longest:
                longest = current
        else:
            current = 1
    return longest
"""
# Student B copied A and renamed every identifier (normalisation should still see it as the same code).
SOLUTION_B_COPY = """    best_run = 1
    run_len = 1
    for k in range(1, n):
        if values[k] > values[k - 1]:
            run_len += 1
            if run_len > best_run:
                best_run = run_len
        else:
            run_len = 1
    return best_run
"""
# Student C wrote an honest, different short solution to the same problem.
SOLUTION_C_OWN = """    answer, start = 1, 0
    for j in range(1, n + 1):
        if j == n or values[j] <= values[j - 1]:
            answer = max(answer, j - start)
            start = j
    return answer
"""


def student(solution: str) -> str:
    return LARGE_STARTER.replace(TODO, solution)
