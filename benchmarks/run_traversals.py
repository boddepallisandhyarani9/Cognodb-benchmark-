import itertools
import sys

from adapters import get_adapters
from common import append_result, get_fixed_start_nodes, summarize, timed_run
from queries import params_for, query_for

HOP_WORKLOADS = ["traversal_1hop", "traversal_2hop", "traversal_3hop"]


def main(platforms: list[str] | None = None):
    start_nodes = get_fixed_start_nodes(n=200)
    node_cycle = itertools.cycle(start_nodes)

    for adapter in get_adapters(platforms):
        print(f"\n=== {adapter.name} : traversals ===")
        for workload in HOP_WORKLOADS:
            q = query_for(adapter.kind, workload)

            def run_once(adapter=adapter, q=q, workload=workload):
                node_id = next(node_cycle)
                params = params_for(adapter.kind, workload, node_id)
                adapter.query(q, params)

            latencies, failures = timed_run(run_once)
            append_result(summarize(adapter.name, workload, latencies, failures))
        adapter.close()


if __name__ == "__main__":
    platforms = sys.argv[1:] or None
    main(platforms)
