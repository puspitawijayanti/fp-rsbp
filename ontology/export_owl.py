"""Export the Disaster Aid knowledge base (kb/knowledge.yaml + kb/cases.yaml) to an OWL 2 ontology for Protégé.

The ontology mirrors the Neo4j graph built by src/loader.py:
  - every Neo4j label            -> OWL class
  - every Neo4j node             -> OWL named individual (IRI = node id)
  - every Neo4j relationship     -> OWL object property assertion
  - node properties              -> OWL data property assertions
  - relationship properties      -> OWL axiom annotations on the assertion (shown with "@" in Protégé)
The inference results (ENTITLED_TO, UNMET, MISSING) are computed with the same logic as src/inference.py
and added as assertions, so the output of each case can be inspected in Protégé too.

Usage:  python ontology/export_owl.py [kb_dir] [output.owl]
Needs:  pip install rdflib pyyaml
"""
import sys
from datetime import date
from pathlib import Path

import yaml
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

BASE = "http://www.semanticweb.org/rsbp/disaster-aid"
DA = Namespace(BASE + "#")

g = Graph()
g.bind("da", DA)
g.bind("owl", OWL)


# ---------------------------------------------------------------- vocabulary
def cls(name, label, comment, neo4j=None, parent=None):
    c = DA[name]
    g.add((c, RDF.type, OWL.Class))
    g.add((c, RDFS.label, Literal(label)))
    g.add((c, RDFS.comment, Literal(comment)))
    if neo4j:
        g.add((c, DA.neo4jName, Literal(neo4j)))
    if parent:
        g.add((c, RDFS.subClassOf, DA[parent]))
    return c


def oprop(name, neo4j, domain, rng, comment, transitive=False, functional=False, parent=None):
    p = DA[name]
    g.add((p, RDF.type, OWL.ObjectProperty))
    g.add((p, RDFS.label, Literal(name)))
    g.add((p, RDFS.comment, Literal(comment)))
    if neo4j:
        g.add((p, DA.neo4jName, Literal(neo4j)))
    if domain:
        g.add((p, RDFS.domain, DA[domain]))
    if rng:
        g.add((p, RDFS.range, DA[rng]))
    if transitive:
        g.add((p, RDF.type, OWL.TransitiveProperty))
    if functional:
        g.add((p, RDF.type, OWL.FunctionalProperty))
    if parent:
        g.add((p, RDFS.subPropertyOf, DA[parent]))
    return p


def dprop(name, rng, comment, domain=None, functional=False):
    p = DA[name]
    g.add((p, RDF.type, OWL.DatatypeProperty))
    g.add((p, RDFS.label, Literal(name)))
    g.add((p, RDFS.comment, Literal(comment)))
    g.add((p, RDFS.range, rng))
    if domain:
        g.add((p, RDFS.domain, DA[domain]))
    if functional:
        g.add((p, RDF.type, OWL.FunctionalProperty))
    return p


def aprop(name, comment):
    p = DA[name]
    g.add((p, RDF.type, OWL.AnnotationProperty))
    g.add((p, RDFS.label, Literal(name)))
    g.add((p, RDFS.comment, Literal(comment)))
    return p


def build_vocabulary():
    o = URIRef(BASE)
    g.add((o, RDF.type, OWL.Ontology))
    g.add((o, RDFS.label, Literal("Disaster Aid Knowledge-Based System")))
    g.add((o, RDFS.comment, Literal(
        "OWL version of the Neo4j knowledge graph of the RSBP final project (Disaster Aid KBS). "
        "Generated from kb/knowledge.yaml and kb/cases.yaml by ontology/export_owl.py. "
        "entitledTo, hasUnmetCondition and missingDocument are inference results computed with the same "
        "logic as src/inference.py.")))
    g.add((o, OWL.versionInfo, Literal(f"generated {date.today().isoformat()}")))

    aprop("neo4jName", "Name of the matching label or relationship type in the Neo4j graph.")
    aprop("nominal", "Amount in rupiah granted by the rule (Neo4j: GRANTS.nominal).")
    aprop("role", "Role of the agency for this aid (Neo4j: DISBURSED_BY.role).")
    aprop("mandatory", "Whether the document is mandatory (Neo4j: REQUIRES_DOC.mandatory).")
    aprop("forAid", "Aid for which the substitution or missing document applies "
                    "(Neo4j: SUBSTITUTABLE_BY.aids, MISSING.for_aid).")
    aprop("basis", "Article that is the legal basis of this link (Neo4j: SUBSTITUTABLE_BY.basis, PREREQUISITE_OF.basis).")
    aprop("implied", "true if the document order is implied by the text, not stated (Neo4j: PREREQUISITE_OF.implied).")
    aprop("viaRule", "Rule that produced this inference result (Neo4j: ENTITLED_TO.rule_id, UNMET.rule_id).")

    top = [
        ("Regulation", "Regulation", "A legal regulation (UU, PP, Pergub, Perbup, Perka BNPB)."),
        ("Article", "Article", "An article of a regulation, with a verbatim quote."),
        ("Rule", "Rule", "An aid eligibility rule encoded from one or more articles (with its FOL formula)."),
        ("Condition", "Condition", "One condition of a rule: variable, operator, value and condition group."),
        ("AidEntitlement", "Aid entitlement", "A concrete aid a victim can receive."),
        ("AidType", "Aid type", "Node of the aid type taxonomy."),
        ("DisasterType", "Disaster type", "Node of the disaster type taxonomy (UU 24/2007 Pasal 1)."),
        ("DamageLevel", "Damage level", "House damage level (not used by any rule yet)."),
        ("Region", "Region", "Administrative region (province or district)."),
        ("Agency", "Agency", "Government body or official involved in aid."),
        ("Document", "Document", "A document required to claim aid."),
        ("Procedure", "Procedure", "Claim procedure of an aid."),
        ("Step", "Step", "One step of a procedure."),
        ("Event", "Event", "A disaster event with a type, date and region."),
        ("Case", "Case", "A victim or claimant case (test scenario)."),
        ("Fact", "Fact", "One fact about a case (variable = value)."),
    ]
    for name, label, comment in top:
        cls(name, label, comment, neo4j=name)
    # all top-level classes are pairwise disjoint (lets the reasoner catch modelling errors)
    lst = BNode()
    from rdflib.collection import Collection
    Collection(g, lst, [DA[n] for n, _, _ in top])
    dj = BNode()
    g.add((dj, RDF.type, OWL.AllDisjointClasses))
    g.add((dj, OWL.members, lst))

    for name, label, typ in [("UndangUndang", "Undang-Undang (UU)", "UU"),
                             ("PeraturanPemerintah", "Peraturan Pemerintah (PP)", "PP"),
                             ("PeraturanGubernur", "Peraturan Gubernur (Pergub)", "Pergub"),
                             ("PeraturanBupati", "Peraturan Bupati (Perbup)", "Perbup"),
                             ("PeraturanKepalaBNPB", "Peraturan Kepala BNPB (Perka)", "Perka")]:
        cls(name, label, f"Regulation with type '{typ}'.", parent="Regulation")
    cls("Province", "Province", "Region with level 'province'.", parent="Region")
    cls("District", "District", "Region with level 'district' (kabupaten/kota).", parent="Region")

    # object properties (Neo4j relationship types)
    oprop("withinRegion", "WITHIN", "Region", "Region", "Region lies within another region. Transitive, so the "
          "reasoner derives WITHIN*.", transitive=True)
    oprop("subtypeOf", "SUBTYPE_OF", None, None, "Taxonomy link (parent of the two typed versions).", transitive=True)
    oprop("disasterSubtypeOf", "SUBTYPE_OF", "DisasterType", "DisasterType", "Disaster type is a subtype of another.",
          transitive=True, parent="subtypeOf")
    oprop("aidSubtypeOf", "SUBTYPE_OF", "AidType", "AidType", "Aid type is a subtype of another.",
          transitive=True, parent="subtypeOf")
    oprop("replaces", "REPLACES", "Regulation", "Regulation", "Regulation replaces (revokes) an older one.")
    oprop("partOf", "PART_OF", "Article", "Regulation", "Article belongs to a regulation.", functional=True)
    oprop("issuedBy", "ISSUED_BY", "Document", "Agency", "Agency that issues the document.")
    oprop("substitutableBy", "SUBSTITUTABLE_BY", "Document", "Document",
          "Document may be replaced by another, only for the aids in the forAid annotation.")
    oprop("prerequisiteOf", "PREREQUISITE_OF", "Document", "Document",
          "Document must be obtained before another. Transitive (Neo4j query uses PREREQUISITE_OF*).", transitive=True)
    oprop("ofAidType", "OF_TYPE", "AidEntitlement", "AidType", "Type of the aid.")
    oprop("ofDisasterType", "OF_TYPE", "Event", "DisasterType", "Type of the disaster event.")
    oprop("disbursedBy", "DISBURSED_BY", "AidEntitlement", "Agency", "Agency that gives/coordinates the aid "
          "(role in annotation).")
    oprop("requiresDocument", "REQUIRES_DOC", "AidEntitlement", "Document", "Document required to claim the aid.")
    oprop("claimedVia", "CLAIMED_VIA", "AidEntitlement", "Procedure", "Procedure to claim the aid.")
    oprop("hasStep", "HAS_STEP", "Procedure", "Step", "Procedure has this step.")
    oprop("performedBy", "PERFORMED_BY", "Step", "Agency", "Agency that performs the step.")
    oprop("nextStep", "NEXT", "Step", "Step", "The following step in the procedure.")
    oprop("stepBasis", None, "Step", "Article", "Article the step comes from (Neo4j: Step.basis property).")
    oprop("grants", "GRANTS", "Rule", "AidEntitlement", "Aid granted when the rule fires (amount in annotation).")
    oprop("derivedFrom", "DERIVED_FROM", "Rule", "Article", "Article(s) the rule is encoded from.")
    oprop("appliesTo", "APPLIES_TO", "Rule", "DisasterType", "Disaster type the rule applies to (and its subtypes).")
    oprop("appliesIn", "APPLIES_IN", "Rule", "Region", "Region the rule is limited to; none = nationwide.")
    oprop("requiresCondition", "REQUIRES", "Rule", "Condition", "Condition of the rule.")
    oprop("supersedes", "SUPERSEDES", "Rule", "Rule", "Rule supersedes an older rule.")
    oprop("occurredIn", "OCCURRED_IN", "Event", "Region", "Region where the event happened.")
    oprop("experienced", "EXPERIENCED", "Case", "Event", "Case experienced this disaster event.")
    oprop("livesIn", "LIVES_IN", "Case", "Region", "Region where the victim lives.")
    oprop("hasFact", "HAS_FACT", "Case", "Fact", "Fact about the case.")
    oprop("holdsDocument", "HOLDS", "Case", "Document", "Document the claimant already holds.")
    oprop("entitledTo", "ENTITLED_TO", "Case", "AidEntitlement", "INFERENCE RESULT: the case is entitled to this aid "
          "(rule in the viaRule annotation).")
    oprop("hasUnmetCondition", "UNMET", "Case", "Condition", "INFERENCE RESULT: condition still unmet for a relevant "
          "rule (gate conditions hold).")
    oprop("missingDocument", "MISSING", "Case", "Document", "INFERENCE RESULT: mandatory document not held and not "
          "replaced by an allowed substitute (aid in the forAid annotation).")

    # data properties (Neo4j node properties)
    dprop("identifier", XSD.string, "The id used in Neo4j and in the YAML files.")
    dprop("regulationType", XSD.string, "UU, PP, Pergub, Perbup or Perka.", "Regulation")
    dprop("number", XSD.string, "Regulation number or article number.")
    dprop("year", XSD.integer, "Year of the regulation.", "Regulation")
    dprop("title", XSD.string, "Title of the regulation.", "Regulation")
    dprop("status", XSD.string, "Legal status: berlaku, dicabut, belum_diverifikasi.", "Regulation")
    dprop("statusNote", XSD.string, "Note on how the status was checked.", "Regulation")
    dprop("url", XSD.anyURI, "Link to the PDF.", "Regulation")
    dprop("validFrom", XSD.dateTime, "Start of validity.")
    dprop("validTo", XSD.dateTime, "End of validity.")
    dprop("quote", XSD.string, "Verbatim quote from the regulation PDF.", "Article")
    dprop("verified", XSD.boolean, "Quote checked against the PDF.", "Article")
    dprop("level", XSD.string, "national / province / district / village.")
    dprop("bpsCode", XSD.string, "BPS region code.", "Region")
    dprop("category", XSD.string, "Category of a document or aid.")
    dprop("replaceable", XSD.boolean, "Document can in principle be replaced.", "Document")
    dprop("instruction", XSD.string, "How to obtain the document.", "Document")
    dprop("seq", XSD.integer, "Order of the step.", "Step")
    dprop("fol", XSD.string, "First-order logic formula of the rule.", "Rule")
    dprop("modality", XSD.string, "berhak / diberikan / program / prioritas, from the verb in the article.", "Rule")
    dprop("note", XSD.string, "Encoder note.", "Rule")
    dprop("conditionGroup", XSD.integer, "Condition group (Neo4j: grp). The rule fires if all conditions of one "
          "group hold.", "Condition")
    dprop("variable", XSD.string, "Name of the case variable.")
    dprop("operator", XSD.string, "=, in (values split by |), >= or <=.", "Condition")
    dprop("requiredValue", XSD.string, "Value the condition requires (Neo4j: Condition.value).", "Condition")
    dprop("gate", XSD.boolean, "Gate condition: says who the rule is about.", "Condition")
    dprop("factValue", XSD.string, "Value of the fact (Neo4j: Fact.value).", "Fact")
    dprop("eventDate", XSD.dateTime, "Date of the event (Neo4j: Event.date).", "Event")
    dprop("profile", XSD.string, "Short description of the case.", "Case")
    dprop("kind", XSD.string, "real-event or synthetic.", "Case")


# ---------------------------------------------------------------- individuals
def ind(iri, klass, label=None, ident=None):
    i = DA[iri]
    g.add((i, RDF.type, OWL.NamedIndividual))
    g.add((i, RDF.type, DA[klass]))
    if label is not None:
        g.add((i, RDFS.label, Literal(str(label))))
    if ident is not None:
        g.add((i, DA.identifier, Literal(str(ident))))
    return i


def lit(v, dt=None):
    return Literal(v, datatype=dt) if dt else Literal(v)


def put(s, p, v, dt=None):
    if v is None:
        return
    if dt == XSD.date:  # HermiT/OWL 2 has no xsd:date, so store dates as xsd:dateTime at midnight
        v, dt = f"{v}T00:00:00", XSD.dateTime
    g.add((s, DA[p], lit(v, dt)))


def edge(s, p, o, **ann):
    """Object property assertion; relationship properties become axiom annotations."""
    s, p, o = DA[s], DA[p], DA[o]
    g.add((s, p, o))
    if ann:
        ax = BNode()
        g.add((ax, RDF.type, OWL.Axiom))
        g.add((ax, OWL.annotatedSource, s))
        g.add((ax, OWL.annotatedProperty, p))
        g.add((ax, OWL.annotatedTarget, o))
        for k, vals in ann.items():
            for v in (vals if isinstance(vals, list) else [vals]):
                if v is None:
                    continue
                if isinstance(v, URIRef):
                    g.add((ax, DA[k], v))
                elif isinstance(v, bool):
                    g.add((ax, DA[k], Literal(v)))
                elif isinstance(v, int):
                    g.add((ax, DA[k], Literal(v, datatype=XSD.integer)))
                else:
                    g.add((ax, DA[k], Literal(v)))


DT = lambda n: f"DT_{n}"  # noqa: E731  disaster type individual
AT = lambda n: f"AT_{n}"  # noqa: E731  aid type individual
REG_CLASS = {"UU": "UndangUndang", "PP": "PeraturanPemerintah", "Pergub": "PeraturanGubernur",
             "Perbup": "PeraturanBupati", "Perka": "PeraturanKepalaBNPB"}


def cond_iri(rule_id, c):
    return f"{rule_id}_G{c['group']}_{c['variable']}"


def build_knowledge(k):
    tax = k["taxonomy"]
    for name, parent in tax["disaster_types"].items():
        ind(DT(name), "DisasterType", name, name)
    for name, parent in tax["disaster_types"].items():
        if parent:
            edge(DT(name), "disasterSubtypeOf", DT(parent))
    for name, parent in tax["aid_types"].items():
        ind(AT(name), "AidType", name, name)
    for name, parent in tax["aid_types"].items():
        if parent:
            edge(AT(name), "aidSubtypeOf", AT(parent))
    for name in tax["damage_levels"]:
        ind(f"DL_{name}", "DamageLevel", name, name)

    for r in k["regions"]:
        i = ind(r["id"], "Province" if r["level"] == "province" else "District", r["name"], r["id"])
        put(i, "level", r["level"])
        put(i, "bpsCode", r.get("bps_code"))
    for r in k["regions"]:
        if r.get("parent"):
            edge(r["id"], "withinRegion", r["parent"])

    for r in k["regulations"]:
        i = ind(r["id"], REG_CLASS[r["type"]], f"{r['type']} {r['number']}/{r['year']}", r["id"])
        put(i, "regulationType", r["type"])
        put(i, "number", str(r["number"]))
        put(i, "year", r["year"], XSD.integer)
        put(i, "title", r.get("title"))
        put(i, "status", r.get("status"))
        put(i, "statusNote", r.get("status_note"))
        put(i, "url", r.get("url"), XSD.anyURI)
        put(i, "validFrom", r.get("valid_from"), XSD.date)
        put(i, "validTo", r.get("valid_to"), XSD.date)
    for r in k["regulations"]:
        if r.get("replaces"):
            edge(r["id"], "replaces", r["replaces"])

    for a in k["articles"]:
        i = ind(a["id"], "Article", f"{a['regulation']} {a['number']}", a["id"])
        put(i, "number", a["number"])
        put(i, "quote", a["quote"])
        put(i, "verified", True, XSD.boolean)
        edge(a["id"], "partOf", a["regulation"])

    for a in k["agencies"]:
        i = ind(a["id"], "Agency", a["name"], a["id"])
        put(i, "level", a.get("level"))

    for d in k["documents"]:
        i = ind(d["id"], "Document", d["name"], d["id"])
        put(i, "category", d.get("category"))
        put(i, "replaceable", d.get("replaceable"), XSD.boolean)
        put(i, "instruction", d.get("instruction"))
        if d.get("issued_by"):
            edge(d["id"], "issuedBy", d["issued_by"])
    for link in k["document_links"]:
        if link["rel"] == "SUBSTITUTABLE_BY":
            edge(link["from"], "substitutableBy", link["to"],
                 forAid=[DA[x] for x in link.get("aids", [])], basis=DA[link["basis"]] if link.get("basis") else None)
        elif link["rel"] == "PREREQUISITE_OF":
            edge(link["from"], "prerequisiteOf", link["to"],
                 basis=DA[link["basis"]] if link.get("basis") else None, implied=link.get("implied"))
        else:
            raise ValueError(f"unknown document link {link['rel']}")

    for a in k["aid"]:
        i = ind(a["id"], "AidEntitlement", a["name"], a["id"])
        put(i, "category", a.get("category"))
        edge(a["id"], "ofAidType", AT(a["type"]))
        for ag in a["agencies"]:
            edge(a["id"], "disbursedBy", ag["id"], role=ag["role"])
        for doc in a["requires_docs"]:
            edge(a["id"], "requiresDocument", doc, mandatory=True)

    for p in k["procedures"]:
        i = ind(p["id"], "Procedure", p["name"], p["id"])
        put(i, "level", p.get("level"))
        for aid in p["aids"]:
            edge(aid, "claimedVia", p["id"])
        prev = None
        for n, s in enumerate(p["steps"], 1):
            sid = f"{p['id']}_S{n}"
            si = ind(sid, "Step", s["name"], sid)
            put(si, "seq", n, XSD.integer)
            edge(p["id"], "hasStep", sid)
            edge(sid, "performedBy", s["agency"])
            edge(sid, "stepBasis", s["basis"])
            if prev:
                edge(prev, "nextStep", sid)
            prev = sid

    for r in k["rules"]:
        i = ind(r["id"], "Rule", f"{r['id']} - {r['name']}", r["id"])
        put(i, "validFrom", r["valid_from"], XSD.date)
        put(i, "validTo", r.get("valid_to"), XSD.date)
        put(i, "fol", r["fol"])
        put(i, "modality", r["modality"])
        put(i, "note", r.get("note"))
        edge(r["id"], "grants", r["grants"], nominal=r.get("nominal"))
        for art in r["articles"]:
            edge(r["id"], "derivedFrom", art)
        for t in r["applies_to"]:
            edge(r["id"], "appliesTo", DT(t))
        for rg in r.get("scope", []):
            edge(r["id"], "appliesIn", rg)
        for c in r["conditions"]:
            cid = cond_iri(r["id"], c)
            ci = ind(cid, "Condition", f"{r['id']}: {c['variable']} {c['operator']} {c['value']}")
            put(ci, "conditionGroup", c["group"], XSD.integer)
            put(ci, "variable", c["variable"])
            put(ci, "operator", c["operator"])
            put(ci, "requiredValue", str(c["value"]))
            put(ci, "gate", bool(c.get("gate", False)), XSD.boolean)
            edge(r["id"], "requiresCondition", cid)
        if r.get("supersedes"):
            edge(r["id"], "supersedes", r["supersedes"])


def build_cases(cases):
    for c in cases["cases"]:
        ev = c["event"]
        if (DA[ev["id"]], RDF.type, DA.Event) not in g:
            e = ind(ev["id"], "Event", ev["name"], ev["id"])
            put(e, "eventDate", ev["date"], XSD.date)
            edge(ev["id"], "ofDisasterType", DT(ev["type"]))
            edge(ev["id"], "occurredIn", c["region"])
        i = ind(c["id"], "Case", f"{c['id']} - {c['profile']}", c["id"])
        put(i, "profile", c["profile"])
        put(i, "kind", c["kind"])
        edge(c["id"], "experienced", ev["id"])
        edge(c["id"], "livesIn", c["region"])
        for var, val in c["facts"].items():
            fid = f"{c['id']}_{var}"
            f = ind(fid, "Fact", f"{c['id']}: {var} = {val}")
            put(f, "variable", var)
            put(f, "factValue", str(val))
            edge(c["id"], "hasFact", fid)
        for doc in c["documents"]:
            edge(c["id"], "holdsDocument", doc)


# ---------------------------------------------------------------- inference (same logic as src/inference.py)
def ancestors(parents, start):
    out, cur = [start], start
    while parents.get(cur):
        cur = parents[cur]
        out.append(cur)
    return out


def satisfied(op, actual, required):
    if actual is None:
        return False
    if op == "=":
        return actual == required
    if op == "in":
        return isinstance(required, str) and actual in required.split("|")
    try:
        a, r = float(actual), float(required)
    except (TypeError, ValueError):
        return False
    return a >= r if op == ">=" else a <= r if op == "<=" else False


def infer(k, case):
    dparents = k["taxonomy"]["disaster_types"]
    rparents = {r["id"]: r.get("parent") for r in k["regions"]}
    ev_date = date.fromisoformat(case["event"]["date"])
    types = set(ancestors(dparents, case["event"]["type"]))
    regions = set(ancestors(rparents, case["region"]))
    facts = {v: str(x) for v, x in case["facts"].items()}
    superseded_by = {}
    for r in k["rules"]:
        if r.get("supersedes"):
            superseded_by.setdefault(r["supersedes"], []).append(r)

    entitled, unmet = [], []
    for r in k["rules"]:
        if not types & set(r["applies_to"]):
            continue
        if date.fromisoformat(r["valid_from"]) > ev_date:
            continue
        if r.get("valid_to") and ev_date > date.fromisoformat(r["valid_to"]):
            continue
        if any(date.fromisoformat(r2["valid_from"]) <= ev_date for r2 in superseded_by.get(r["id"], [])):
            continue
        if r.get("scope") and not regions & set(r["scope"]):
            continue
        groups = {}
        for c in r["conditions"]:
            ok = satisfied(c["operator"], facts.get(c["variable"]), c["value"])
            groups.setdefault(c["group"], []).append((c, ok))
        if any(all(ok for _, ok in grp) for grp in groups.values()):
            entitled.append((r["id"], r["grants"]))
            continue
        best = min(groups.values(), key=lambda grp: sum(not ok for _, ok in grp))
        if not all(ok for c, ok in best if c.get("gate", False)):
            continue
        unmet += [(r["id"], r["grants"], cond_iri(r["id"], c), c["variable"]) for c, ok in best if not ok]

    aids = {a["id"]: a for a in k["aid"]}
    subs = [l for l in k["document_links"] if l["rel"] == "SUBSTITUTABLE_BY"]
    held = set(case["documents"])
    missing = []
    for _, aid in entitled:
        for d in aids[aid]["requires_docs"]:
            if d in held:
                continue
            if any(l["from"] == d and l["to"] in held and aid in l.get("aids", []) for l in subs):
                continue
            missing.append((aid, d))
    return entitled, unmet, missing


def build_inference(k, cases):
    report = []
    for c in cases["cases"]:
        entitled, unmet, missing = infer(k, c)
        by_aid = {}
        for rule, aid in entitled:
            by_aid.setdefault(aid, []).append(DA[rule])
        for aid, rules in by_aid.items():
            edge(c["id"], "entitledTo", aid, viaRule=rules)
        by_cond = {}
        for rule, aid, cid, var in unmet:
            by_cond.setdefault(cid, []).append(DA[rule])
        for cid, rules in by_cond.items():
            edge(c["id"], "hasUnmetCondition", cid, viaRule=rules)
        by_doc = {}
        for aid, d in missing:
            by_doc.setdefault(d, []).append(DA[aid])
        for d, aids in by_doc.items():
            edge(c["id"], "missingDocument", d, forAid=aids)
        report.append((c, entitled, unmet, missing))
    return report


def check_expected(report):
    """Compare with `expected` in cases.yaml, like tests/evaluate.py."""
    exact = 0
    for c, entitled, unmet, missing in report:
        exp = c["expected"]
        got = ({a for _, a in entitled}, {(a, v) for _, a, _, v in unmet}, set(missing))
        want = (set(exp.get("entitled", [])),
                {(a, x) for a, xs in exp.get("unmet", {}).items() for x in xs},
                {(a, x) for a, xs in exp.get("missing_docs", {}).items() for x in xs})
        ok = got == want
        exact += ok
        print(f"  {c['id']}: {'PASS' if ok else 'FAIL'}"
              + ("" if ok else f"  got={got} want={want}"))
    print(f"  exact-match cases: {exact}/{len(report)}")
    return exact == len(report)


def main():
    kb = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "kb"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent / "disaster-aid.owl"
    k = yaml.safe_load((kb / "knowledge.yaml").read_text(encoding="utf-8"))
    cases = yaml.safe_load((kb / "cases.yaml").read_text(encoding="utf-8"))
    build_vocabulary()
    build_knowledge(k)
    build_cases(cases)
    print("inference check against kb/cases.yaml:")
    report = build_inference(k, cases)
    check_expected(report)
    g.serialize(destination=str(out), format="xml", encoding="utf-8")
    n_ind = len(set(g.subjects(RDF.type, OWL.NamedIndividual)))
    print(f"wrote {out}  ({len(g)} triples, {n_ind} individuals)")


if __name__ == "__main__":
    main()
