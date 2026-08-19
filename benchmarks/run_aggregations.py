import sys

from adapters import get_adapters
from common import append_result, summarize, timed_run
from queries import params_for, query_for


def main(platforms: list[str] | None = None):
    for adapter in get_adapters(platforms):
        print(f"\n=== {adapter.name} : aggregation ===")
        q = query_for(adapter.kind, "aggregation")

        def run_once(adapter=adapter, q=q):
            adapter.query(q, params_for(adapter.kind, "aggregation", 0))

        # Aggregations over the whole dataset are heavier than point queries;
        # fewer iterations is reasonable here, but keep it explicit and
        # document the choice in the README rather than silently diverging
        # from the 100-iteration default.
        latencies, failures = timed_run(run_once, iterations=30, warmup=5)
        append_result(summarize(adapter.name, "aggregation", latencies, failures))
        adapter.close()


if __name__ == "__main__":
    platforms = sys.argv[1:] or None
    main(platforms)
