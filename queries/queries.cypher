// Cypher queries of the Disaster Aid knowledge-based system.
// Use in Neo4j Desktop: open instance "disaster-aid" > Query, select database `disasteraid`, paste one statement at a time.
// The same queries (with $parameters) run inside src/inference.py. Here the parameters are fixed to example values:
//   case C6 (Tabanan, death of a family member), aid A_DUKA_BALI, document KEPUTUSAN_BUPATI_KRW,
//   disaster type banjir, region KAB_TABANAN, date 2026-04-05.
// Q1-Q3 read relationships derived by the inference run (python -m tests.evaluate or the Analisis button).

// ---------------------------------------------------------------- Q1a: evaluate every applicable rule for a case
// Applicability: disaster type (SUBTYPE_OF*), validity date, region scope (WITHIN*), supersession.
// Output: one row per condition with the case's fact and whether the condition is satisfied.
MATCH (c:Case {id:'C6'})-[:EXPERIENCED]->(e:Event)-[:OF_TYPE]->(:DisasterType)-[:SUBTYPE_OF*0..]->(dt:DisasterType)
MATCH (r:Rule)-[:APPLIES_TO]->(dt)
WHERE date(r.valid_from) <= e.date AND (r.valid_to IS NULL OR e.date <= date(r.valid_to))
  AND NOT EXISTS { MATCH (r2:Rule)-[:SUPERSEDES]->(r) WHERE date(r2.valid_from) <= e.date }
  AND ( NOT EXISTS { MATCH (r)-[:APPLIES_IN]->(:Region) }
        OR EXISTS { MATCH (c)-[:LIVES_IN]->(:Region)-[:WITHIN*0..]->(x:Region)<-[:APPLIES_IN]-(r) } )
WITH DISTINCT c, r
MATCH (r)-[:REQUIRES]->(cond:Condition)
OPTIONAL MATCH (c)-[:HAS_FACT]->(f:Fact {variable: cond.variable})
RETURN r.id AS rule, cond.grp AS grp, cond.variable AS variable, cond.operator AS op, cond.value AS required,
       f.value AS actual,
       coalesce(CASE cond.operator
         WHEN '='  THEN f.value = cond.value
         WHEN 'in' THEN f.value IN split(cond.value, '|')
         WHEN '>=' THEN toFloat(f.value) >= toFloat(cond.value)
         WHEN '<=' THEN toFloat(f.value) <= toFloat(cond.value) END, false) AS satisfied
ORDER BY rule, variable;

// ---------------------------------------------------------------- Q1: what aid, and which rule and article say so
MATCH (c:Case {id:'C6'})-[e:ENTITLED_TO]->(a:AidEntitlement)
MATCH (r:Rule {id:e.rule_id})-[g:GRANTS]->(a)
MATCH (r)-[:DERIVED_FROM]->(ar:Article)-[:PART_OF]->(reg:Regulation)
RETURN a.id AS aid, a.name AS aid_name, g.nominal AS rupiah, r.id AS rule, r.modality AS modality,
       reg.id AS regulation, ar.number AS article, ar.quote AS quote, reg.url AS pdf
ORDER BY aid, article;

// ---------------------------------------------------------------- Q2: which conditions are not met yet
MATCH (c:Case {id:'C2'})-[u:UNMET]->(k:Condition)
MATCH (r:Rule {id:u.rule_id})-[:GRANTS]->(a:AidEntitlement)
RETURN a.id AS aid, a.name AS aid_name, r.id AS rule, k.variable AS condition, k.operator + ' ' + k.value AS required;

// ---------------------------------------------------------------- Q3: missing documents and allowed substitutes
MATCH (c:Case {id:'C6'})-[m:MISSING]->(d:Document)
OPTIONAL MATCH (d)-[s:SUBSTITUTABLE_BY]->(alt:Document) WHERE m.for_aid IN s.aids
OPTIONAL MATCH (d)-[:ISSUED_BY]->(ag:Agency)
RETURN m.for_aid AS aid, d.id AS document, d.name AS name, d.instruction AS instruction,
       ag.name AS issued_by, collect(DISTINCT alt.name) AS substitutes
ORDER BY aid, document;

// ---------------------------------------------------------------- Q4: order in which to obtain documents for document Z
// Deepest prerequisite first; documents with the same depth can be obtained in parallel.
MATCH (d:Document {id:'KEPUTUSAN_BUPATI_KRW'})
OPTIONAL MATCH p=(pre:Document)-[:PREREQUISITE_OF*]->(d)
WITH d, pre, max(length(p)) AS depth
RETURN d.name AS target, pre.name AS prerequisite, depth
ORDER BY depth DESC;

// ---------------------------------------------------------------- Q5: which agency gives the aid, and the procedure
MATCH (a:AidEntitlement {id:'A_DUKA_BALI'})
OPTIONAL MATCH (a)-[db:DISBURSED_BY]->(ag:Agency)
WITH a, collect(ag.name + ' (' + db.role + ')') AS agencies
MATCH (a)-[:CLAIMED_VIA]->(:Procedure)-[:HAS_STEP]->(s:Step)-[:PERFORMED_BY]->(g:Agency)
RETURN a.name AS aid, agencies, s.seq AS step_no, s.name AS step, g.name AS performed_by, s.basis AS article_id
ORDER BY step_no;

// ---------------------------------------------------------------- Q6: rules for a disaster, region and date; replaced?
MATCH (:DisasterType {name:'banjir'})-[:SUBTYPE_OF*0..]->(dt:DisasterType)<-[:APPLIES_TO]-(r:Rule)
WHERE NOT EXISTS { MATCH (r)-[:APPLIES_IN]->(:Region) }
   OR EXISTS { MATCH (:Region {id:'KAB_TABANAN'})-[:WITHIN*0..]->(x:Region)<-[:APPLIES_IN]-(r) }
MATCH (r)-[:DERIVED_FROM]->(:Article)-[:PART_OF]->(reg:Regulation)
WITH r, collect(DISTINCT reg) AS regs
RETURN r.id AS rule, r.name AS name, [x IN regs | x.id] AS regulations, [x IN regs | x.status] AS status,
       date(r.valid_from) <= date('2026-04-05') AND (r.valid_to IS NULL OR date('2026-04-05') <= date(r.valid_to)) AS in_force_on_date,
       any(x IN regs WHERE EXISTS { MATCH (:Regulation)-[:REPLACES]->(x) }) AS regulation_replaced
ORDER BY rule;

// ---------------------------------------------------------------- Q6b: regulations that have been replaced
MATCH (new:Regulation)-[:REPLACES]->(old:Regulation)
RETURN new.id AS replaced_by, old.id AS old_regulation, old.status AS old_status, old.valid_to AS valid_until;

// ---------------------------------------------------------------- Graph views (use the graph result tab)
MATCH (r:Rule {id:'R07'})-[x]->(n) RETURN r, x, n;

MATCH (c:Case {id:'C6'})-[x:ENTITLED_TO|MISSING|UNMET]->(n) RETURN c, x, n;

MATCH p=(:DisasterType)-[:SUBTYPE_OF*]->(:DisasterType) RETURN p;

MATCH p=(:Document)-[:PREREQUISITE_OF*]->(:Document) RETURN p;

MATCH p=(r:Rule)-[:APPLIES_IN]->(:Region)<-[:WITHIN*0..]-(:Region) RETURN p;

// ---------------------------------------------------------------- Knowledge-base checks
// Rules that have no verbatim article quote (should return 0 rows)
MATCH (r:Rule) WHERE NOT EXISTS { MATCH (r)-[:DERIVED_FROM]->(:Article) } RETURN r.id AS rule_without_article;

// Aid with no claim procedure encoded
MATCH (a:AidEntitlement) WHERE NOT EXISTS { MATCH (a)-[:CLAIMED_VIA]->(:Procedure) } RETURN a.id AS aid_without_procedure;

// Node and relationship counts
MATCH (n) RETURN labels(n)[0] AS label, count(*) AS nodes ORDER BY nodes DESC;
