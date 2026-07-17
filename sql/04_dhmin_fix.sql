-- Temporary fix, because dhmin wouldn't use otherwise
-- dhmin uses the source,target tuple to index the edges. Unfortunately real life roadmaps do have such scenarios
-- the quick fix is to just delete those roads from the network. 


-- like this for example:
--       ----+----+----              ----+----+----
--
--           |    |         ==>
--           |    |
--           L----J

-- Deterministic keep-rule: among parallel edges, keep the one with the highest heat
-- demand (tie-break: smallest id, which is itself deterministic since ids are assigned
-- with an explicit ORDER BY in 01_construct_graph.sql). The previous rule (keep smallest
-- id) was order-dependent and made results non-reproducible across runs.
-- NOTE: the demand of the deleted parallel edges is dropped, not merged; see TODO below.
DELETE FROM {output_schema}.{edge_table} e1
USING {output_schema}.{edge_table} e2
WHERE
        (
        (e1.source = e2.source
        AND e1.target = e2.target)
        OR
        (e1.source = e2.target
        AND e1.target = e2.source)
        )
    AND (e1.total_heat_demand < e2.total_heat_demand
         OR (e1.total_heat_demand = e2.total_heat_demand AND e1.id > e2.id))
    AND e1.ags = '{ags}'
    AND e2.ags = '{ags}';
-- TODO(dhmin): deleting parallel edges silently discards their total_heat_demand from
-- the graph. Consider summing the demand of deleted edges into the kept edge instead,
-- so that the graph total matches the linear-heat-density input.