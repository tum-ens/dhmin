-- Temporary fix, because dhmin wouldn't use otherwise
-- dhmin uses the source,target tuple to index the edges. Unfortunately real life roadmaps do have such scenarios
-- the quick fix is to just delete those roads from the network. 


-- like this for example:
--       ----+----+----              ----+----+----
--
--           |    |         ==>
--           |    |
--           L----J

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
    AND e1.id > e2.id
    AND e1.ags = '{ags}'
    AND e2.ags = '{ags}';