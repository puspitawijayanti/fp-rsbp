"""Cypher-based inference over the knowledge graph (rule condition matching + document paths)."""
from .db import run

# A rule applies to a case when: its disaster type matches (SUBTYPE_OF*), it is valid on the event date,
# it is nationwide or its APPLIES_IN region contains the case region (WITHIN*), and it is not superseded.
# It fires when every condition of at least one condition group holds.
EVAL = """
MATCH (c:Case {id:$case})-[:EXPERIENCED]->(e:Event)-[:OF_TYPE]->(:DisasterType)-[:SUBTYPE_OF*0..]->(dt:DisasterType)
MATCH (r:Rule)-[:APPLIES_TO]->(dt)
WHERE date(r.valid_from) <= e.date AND (r.valid_to IS NULL OR e.date <= date(r.valid_to))
  AND NOT EXISTS { MATCH (r2:Rule)-[:SUPERSEDES]->(r) WHERE date(r2.valid_from) <= e.date }
  AND ( NOT EXISTS { MATCH (r)-[:APPLIES_IN]->(:Region) }
        OR EXISTS { MATCH (c)-[:LIVES_IN]->(:Region)-[:WITHIN*0..]->(x:Region)<-[:APPLIES_IN]-(r) } )
WITH DISTINCT c, r
MATCH (r)-[:REQUIRES]->(cond:Condition)
OPTIONAL MATCH (c)-[:HAS_FACT]->(f:Fact {variable: cond.variable})
WITH c, r, cond, f,
  CASE cond.operator
    WHEN '='  THEN f.value = cond.value
    WHEN 'in' THEN f.value IN split(cond.value, '|')
    WHEN '>=' THEN toFloat(f.value) >= toFloat(cond.value)
    WHEN '<=' THEN toFloat(f.value) <= toFloat(cond.value)
  END AS ok
RETURN r.id AS rule, cond.grp AS grp, cond.variable AS variable, cond.operator AS op, cond.gate AS gate,
       cond.value AS expected, f.value AS actual, coalesce(ok, false) AS satisfied
"""


def evaluate(driver, case_id):
    """Derive ENTITLED_TO / UNMET / MISSING for a case, then return an explained result (Q1-Q3, Q5)."""
    run(driver, "MATCH (c:Case {id:$c})-[x:ENTITLED_TO|UNMET|MISSING]->() DELETE x", c=case_id)
    by_rule = {}
    for r in run(driver, EVAL, case=case_id):
        by_rule.setdefault(r["rule"], {}).setdefault(r["grp"], []).append(r)
    for rule, groups in by_rule.items():
        if any(all(x["satisfied"] for x in g) for g in groups.values()):
            run(driver, "MATCH (c:Case {id:$c}),(r:Rule {id:$r})-[:GRANTS]->(a) "
                        "MERGE (c)-[:ENTITLED_TO {rule_id:$r}]->(a)", c=case_id, r=rule)
            continue
        # not entitled: explain only if the case is relevant to the rule (all gate conditions hold)
        best = min(groups.values(), key=lambda g: sum(not x["satisfied"] for x in g))
        if not all(x["satisfied"] for x in best if x["gate"]):
            continue
        for x in best:
            if not x["satisfied"]:
                run(driver, "MATCH (c:Case {id:$c}),(r:Rule {id:$r})-[:REQUIRES]->(k:Condition {variable:$v}) "
                            "MERGE (c)-[:UNMET {rule_id:$r}]->(k)", c=case_id, r=rule, v=x["variable"])
    # a mandatory document is missing unless held, or replaced by a substitute allowed for that aid
    run(driver, """
        MATCH (c:Case {id:$c})-[:ENTITLED_TO]->(a)-[:REQUIRES_DOC {mandatory:true}]->(d:Document)
        WHERE NOT (c)-[:HOLDS]->(d)
          AND NOT EXISTS { MATCH (d)-[s:SUBSTITUTABLE_BY]->(alt:Document)<-[:HOLDS]-(c) WHERE a.id IN s.aids }
        MERGE (c)-[:MISSING {for_aid:a.id}]->(d)""", c=case_id)
    return report(driver, case_id)


def report(driver, case_id):
    entitled = run(driver, """
        MATCH (c:Case {id:$c})-[en:ENTITLED_TO]->(a:AidEntitlement)
        MATCH (r:Rule {id:en.rule_id})-[g:GRANTS]->(a)
        MATCH (r)-[:DERIVED_FROM]->(ar:Article)-[:PART_OF]->(reg:Regulation)
        WITH a, r, g, collect({article: reg.id + ' ' + ar.number, quote: ar.quote, url: reg.url}) AS sources
        OPTIONAL MATCH (a)-[db:DISBURSED_BY]->(ag:Agency)
        WITH a, r, g, sources, collect(ag.name + ' (' + db.role + ')') AS agencies
        OPTIONAL MATCH (a)-[:CLAIMED_VIA]->(:Procedure)-[:HAS_STEP]->(s:Step)
        WITH a, r, g, sources, agencies, s ORDER BY s.seq
        RETURN a.id AS aid, a.name AS name, r.id AS rule, r.modality AS modality, r.fol AS fol,
               g.nominal AS nominal, sources, agencies, collect(s.name) AS steps
        ORDER BY aid""", c=case_id)
    missing = run(driver, """
        MATCH (c:Case {id:$c})-[m:MISSING]->(d:Document)
        OPTIONAL MATCH (d)-[s:SUBSTITUTABLE_BY]->(alt:Document) WHERE m.for_aid IN s.aids
        OPTIONAL MATCH (d)-[:ISSUED_BY]->(ag:Agency)
        RETURN m.for_aid AS aid, d.id AS doc, d.name AS name, d.instruction AS instruction,
               ag.name AS issued_by, collect(DISTINCT alt.name) AS substitutes
        ORDER BY aid, doc""", c=case_id)
    unmet = run(driver, """
        MATCH (c:Case {id:$c})-[u:UNMET]->(k:Condition)
        MATCH (r:Rule {id:u.rule_id})-[:GRANTS]->(a)
        RETURN a.id AS aid, a.name AS aid_name, r.id AS rule, k.variable AS variable,
               k.operator + ' ' + k.value AS required ORDER BY aid, variable""", c=case_id)
    return {"case": case_id, "entitled": entitled, "unmet": unmet, "missing_docs": missing}


def document_order(driver, doc_id):
    """Q4: documents to obtain before doc_id, deepest prerequisite first (same depth = can be done in parallel)."""
    return run(driver, """
        MATCH (d:Document {id:$d})
        OPTIONAL MATCH p=(pre:Document)-[:PREREQUISITE_OF*]->(d)
        WITH d, pre, max(length(p)) AS depth
        RETURN d.name AS target, pre.name AS prerequisite, depth ORDER BY depth DESC""", d=doc_id)


def rules_for(driver, disaster_type, region_id, on_date):
    """Q6: rules applicable to a disaster type, region and date, with the status of their regulation."""
    return run(driver, """
        MATCH (:DisasterType {name:$t})-[:SUBTYPE_OF*0..]->(dt:DisasterType)<-[:APPLIES_TO]-(r:Rule)
        WHERE NOT EXISTS { MATCH (r)-[:APPLIES_IN]->(:Region) }
           OR EXISTS { MATCH (:Region {id:$rg})-[:WITHIN*0..]->(x:Region)<-[:APPLIES_IN]-(r) }
        MATCH (r)-[:DERIVED_FROM]->(:Article)-[:PART_OF]->(reg:Regulation)
        WITH r, collect(DISTINCT reg) AS regs
        RETURN r.id AS rule, r.name AS name, [x IN regs | x.id] AS regulations,
          [x IN regs | x.status] AS regulation_status,
          date(r.valid_from) <= date($d) AND (r.valid_to IS NULL OR date($d) <= date(r.valid_to)) AS in_force_on_date,
          EXISTS { MATCH (:Rule)-[:SUPERSEDES]->(r) } AS superseded,
          any(x IN regs WHERE EXISTS { MATCH (:Regulation)-[:REPLACES]->(x) }) AS regulation_replaced
        ORDER BY rule""", t=disaster_type, rg=region_id, d=on_date)
