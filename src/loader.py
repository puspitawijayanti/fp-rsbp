"""Load kb/knowledge.yaml and kb/cases.yaml into Neo4j.  Run: python -m src.loader"""
import yaml
from pathlib import Path
from .db import get_driver, run, ensure_database, DATABASE

KB = Path(__file__).resolve().parent.parent / "kb"

LABELS = ["Regulation", "Article", "Rule", "AidEntitlement", "Document", "Procedure",
          "Step", "Agency", "Event", "Region", "Case"]
CONSTRAINTS = [f"CREATE CONSTRAINT {l.lower()}_id IF NOT EXISTS FOR (n:{l}) REQUIRE n.id IS UNIQUE"
               for l in LABELS]


def load_taxonomy(d, tax):
    for label, key in [("DisasterType", "disaster_types"), ("AidType", "aid_types")]:
        for name, parent in tax[key].items():
            run(d, f"MERGE (:{label} {{name:$n}})", n=name)
        for name, parent in tax[key].items():
            if parent:
                run(d, f"MATCH (c:{label} {{name:$n}}),(p:{label} {{name:$p}}) MERGE (c)-[:SUBTYPE_OF]->(p)",
                    n=name, p=parent)
    for name in tax["damage_levels"]:
        run(d, "MERGE (:DamageLevel {name:$n})", n=name)


def load_knowledge(d, k):
    run(d, "MATCH (n) DETACH DELETE n")
    for c in CONSTRAINTS:
        run(d, c)
    load_taxonomy(d, k["taxonomy"])
    for r in k["regions"]:
        run(d, "CREATE (n:Region {id:$id, name:$name, level:$level, bps_code:$bps})",
            id=r["id"], name=r["name"], level=r["level"], bps=r.get("bps_code"))
    for r in k["regions"]:
        if r.get("parent"):
            run(d, "MATCH (c:Region {id:$c}),(p:Region {id:$p}) CREATE (c)-[:WITHIN]->(p)", c=r["id"], p=r["parent"])
    for r in k["regulations"]:
        props = {x: v for x, v in r.items() if x not in ("replaces", "region")}
        run(d, "CREATE (n:Regulation) SET n = $p", p=props)
    for r in k["regulations"]:
        if r.get("replaces"):
            run(d, "MATCH (a:Regulation {id:$a}),(b:Regulation {id:$b}) CREATE (a)-[:REPLACES]->(b)",
                a=r["id"], b=r["replaces"])
    for a in k["articles"]:
        run(d, "MATCH (r:Regulation {id:$reg}) "
               "CREATE (a:Article {id:$id, number:$number, quote:$quote, verified:true})-[:PART_OF]->(r)",
            reg=a["regulation"], id=a["id"], number=a["number"], quote=a["quote"])
    for a in k["agencies"]:
        run(d, "CREATE (n:Agency) SET n = $p", p=a)
    for doc in k["documents"]:
        run(d, "CREATE (n:Document) SET n = $p", p={x: v for x, v in doc.items() if x != "issued_by"})
        if doc.get("issued_by"):
            run(d, "MATCH (x:Document {id:$d}),(g:Agency {id:$g}) CREATE (x)-[:ISSUED_BY]->(g)",
                d=doc["id"], g=doc["issued_by"])
    for l in k["document_links"]:
        props = {x: v for x, v in l.items() if x not in ("from", "rel", "to")}
        run(d, f"MATCH (a:Document {{id:$f}}),(b:Document {{id:$t}}) CREATE (a)-[r:{l['rel']}]->(b) SET r = $p",
            f=l["from"], t=l["to"], p=props)
    for a in k["aid"]:
        run(d, "CREATE (n:AidEntitlement {id:$id, name:$name, category:$category}) "
               "WITH n MATCH (t:AidType {name:$type}) CREATE (n)-[:OF_TYPE]->(t)",
            id=a["id"], name=a["name"], category=a["category"], type=a["type"])
        for ag in a["agencies"]:
            run(d, "MATCH (n:AidEntitlement {id:$a}),(g:Agency {id:$g}) CREATE (n)-[:DISBURSED_BY {role:$role}]->(g)",
                a=a["id"], g=ag["id"], role=ag["role"])
        for doc in a["requires_docs"]:
            run(d, "MATCH (n:AidEntitlement {id:$a}),(x:Document {id:$d}) "
                   "CREATE (n)-[:REQUIRES_DOC {mandatory:true}]->(x)", a=a["id"], d=doc)
    for p in k["procedures"]:
        run(d, "CREATE (pr:Procedure {id:$id, name:$name, level:$level})", id=p["id"], name=p["name"], level=p["level"])
        for aid in p["aids"]:
            run(d, "MATCH (a:AidEntitlement {id:$a}),(pr:Procedure {id:$p}) CREATE (a)-[:CLAIMED_VIA]->(pr)",
                a=aid, p=p["id"])
        prev = None
        for i, s in enumerate(p["steps"], 1):
            sid = f"{p['id']}_S{i}"
            run(d, "MATCH (pr:Procedure {id:$p}) "
                   "CREATE (pr)-[:HAS_STEP]->(s:Step {id:$id, name:$n, seq:$i, basis:$basis})",
                p=p["id"], id=sid, n=s["name"], i=i, basis=s["basis"])
            run(d, "MATCH (s:Step {id:$s}),(g:Agency {id:$g}) CREATE (s)-[:PERFORMED_BY]->(g)", s=sid, g=s["agency"])
            if prev:
                run(d, "MATCH (a:Step {id:$a}),(b:Step {id:$b}) CREATE (a)-[:NEXT]->(b)", a=prev, b=sid)
            prev = sid
    for r in k["rules"]:
        run(d, "MATCH (g:AidEntitlement {id:$grants}) "
               "CREATE (r:Rule {id:$id, name:$name, valid_from:$vf, valid_to:$vt, fol:$fol, modality:$modality, note:$note}) "
               "CREATE (r)-[:GRANTS {nominal:$nominal}]->(g)",
            grants=r["grants"], id=r["id"], name=r["name"], vf=r["valid_from"], vt=r.get("valid_to"),
            fol=r["fol"], modality=r["modality"], note=r.get("note"), nominal=r.get("nominal"))
        for art in r["articles"]:
            run(d, "MATCH (r:Rule {id:$r}),(a:Article {id:$a}) CREATE (r)-[:DERIVED_FROM]->(a)", r=r["id"], a=art)
        for t in r["applies_to"]:
            run(d, "MATCH (r:Rule {id:$r}),(t:DisasterType {name:$t}) CREATE (r)-[:APPLIES_TO]->(t)", r=r["id"], t=t)
        for rg in r.get("scope", []):
            run(d, "MATCH (r:Rule {id:$r}),(g:Region {id:$g}) CREATE (r)-[:APPLIES_IN]->(g)", r=r["id"], g=rg)
        for c in r["conditions"]:
            run(d, "MATCH (r:Rule {id:$r}) CREATE (r)-[:REQUIRES]->"
                   "(:Condition {grp:$grp, variable:$variable, operator:$operator, value:$value, gate:$gate})",
                r=r["id"], grp=c["group"], variable=c["variable"], operator=c["operator"], value=c["value"],
                gate=c.get("gate", False))
        if r.get("supersedes"):
            run(d, "MATCH (a:Rule {id:$a}),(b:Rule {id:$b}) CREATE (a)-[:SUPERSEDES]->(b)",
                a=r["id"], b=r["supersedes"])


def load_cases(d, cases):
    for c in cases["cases"]:
        ev = c["event"]
        run(d, "MERGE (e:Event {id:$id}) SET e.name=$name, e.date=date($date) "
               "WITH e MATCH (t:DisasterType {name:$type}) MERGE (e)-[:OF_TYPE]->(t) "
               "WITH e MATCH (r:Region {id:$rid}) MERGE (e)-[:OCCURRED_IN]->(r)",
            id=ev["id"], name=ev["name"], date=ev["date"], type=ev["type"], rid=c["region"])
        run(d, "CREATE (c:Case {id:$id, profile:$profile, kind:$kind}) "
               "WITH c MATCH (e:Event {id:$eid}),(r:Region {id:$rid}) "
               "CREATE (c)-[:EXPERIENCED]->(e), (c)-[:LIVES_IN]->(r)",
            id=c["id"], profile=c["profile"], kind=c["kind"], eid=ev["id"], rid=c["region"])
        for var, val in c["facts"].items():
            run(d, "MATCH (c:Case {id:$c}) CREATE (c)-[:HAS_FACT]->(:Fact {variable:$v, value:$val})",
                c=c["id"], v=var, val=str(val))
        for doc in c["documents"]:
            run(d, "MATCH (c:Case {id:$c}),(x:Document {id:$d}) CREATE (c)-[:HOLDS]->(x)", c=c["id"], d=doc)


if __name__ == "__main__":
    drv = get_driver()
    ensure_database(drv)
    print(f"loading into database '{DATABASE}'")
    load_knowledge(drv, yaml.safe_load((KB / "knowledge.yaml").read_text(encoding="utf-8")))
    load_cases(drv, yaml.safe_load((KB / "cases.yaml").read_text(encoding="utf-8")))
    for row in run(drv, "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label"):
        print(row)
