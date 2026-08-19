import itertools
import sys

from adapters import get_adapters
from common import append_result, get_fixed_start_nodes, summarize, timed_run
from queries import params_for, query_for

# Pick a region value that actually exists in the sample -- adjust after
# inspecting data/sample/nodes.csv (this is a placeholder from the Pokec
# profile schema's region field; document the real value used in the README).
SAMPLE_REGION = "bratislavsky kraj"


def main(platforms: list[str] | None = None):
    start_nodes = get_fixed_start_nodes(n=200)
    node_cycle = itertools.cycle(start_nodes)

    for adapter in get_adapters(platforms):
        print(f"\n=== {adapter.name} : lookups ===")

        # point lookup
        q = query_for(adapter.kind, "point_lookup")

        def run_point(adapter=adapter, q=q):
            node_id = next(node_cycle)
            params = params_for(adapter.kind, "point_lookup", node_id)
            adapter.query(q, params)

        latencies, failures = timed_run(run_point)
        append_result(summarize(adapter.name, "point_lookup", latencies, failures))

        # indexed/filtered lookup
        q = query_for(adapter.kind, "filtered_lookup")

        def run_filtered(adapter=adapter, q=q):
            params = params_for(adapter.kind, "filtered_lookup", 0, region=SAMPLE_REGION)
            adapter.query(q, params)

        latencies, failures = timed_run(run_filtered)
        append_result(summarize(adapter.name, "filtered_lookup", latencies, failures))

        adapter.close()


if __name__ == "__main__":
    platforms = sys.argv[1:] or None
    main(platforms)
