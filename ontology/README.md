# OWL ontology (Protégé)

`disaster-aid.owl` is the OWL 2 version of the Neo4j knowledge graph.

| Neo4j | OWL |
|---|---|
| label (`Rule`, `Case`, ...) | class |
| node | named individual (IRI = node id, e.g. `R07`, `C6`, `KAB_TABANAN`) |
| relationship (`WITHIN`, `GRANTS`, ...) | object property (`withinRegion`, `grants`, ...) |
| node property | data property (`fol`, `quote`, `validFrom`, ...) |
| relationship property (`GRANTS.nominal`, `DISBURSED_BY.role`, ...) | axiom annotation on the assertion (the `@` icon in Protégé) |
| `ENTITLED_TO`, `UNMET`, `MISSING` | `entitledTo`, `hasUnmetCondition`, `missingDocument`, computed with the same logic as `src/inference.py` |

Each class and property has a `neo4jName` annotation with its Neo4j name.
`withinRegion`, `disasterSubtypeOf`, `aidSubtypeOf` and `prerequisiteOf` are transitive, so the reasoner
derives the `*` paths that the Cypher queries use (`WITHIN*0..`, `SUBTYPE_OF*0..`, `PREREQUISITE_OF*`).
Dates are stored as `xsd:dateTime` because HermiT does not support `xsd:date`.

## Open in Protégé

1. File > Open > `ontology/disaster-aid.owl`.
2. Relationships between nodes: Window > Tabs > OntoGraf, then double-click an individual (for example `C6`)
   to expand its links.
3. Entities > Individuals: select an individual to see its object properties, data properties and annotations.
4. Reasoner > HermiT > Start reasoner, to see inferred (yellow) facts such as
   `DT_banjir_bandang disasterSubtypeOf DT_bencana`.

## Example DL queries (DL Query tab, after starting the reasoner)

```
entitledTo value A_DUKA_BALI                      # cases entitled to the Bali death benefit
inverse (entitledTo) value C6                     # aids of case C6
Case and livesIn some (withinRegion value PROV_BALI)
Rule and appliesIn value PROV_BALI
Document and inverse (requiresDocument) value A_DUKA_TBN
```

Queries use the IRI short names. If you switch Protégé to render by label, use the labels instead.
