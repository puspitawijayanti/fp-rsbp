import streamlit as st
from src.db import run, get_driver
from src.inference import evaluate, document_order, rules_for

st.set_page_config(page_title="Disaster Aid KBS", layout="wide")
st.title("Bantuan Bencana: apa yang bisa diklaim korban & langkah selanjutnya")
st.caption("Informasi awal, bukan nasihat hukum. Kelayakan akhir ditetapkan BPBD/Dinsos atau instansi berwenang.")


@st.cache_resource
def driver():
    return get_driver()


drv = driver()

cases = run(drv, "MATCH (c:Case)-[:LIVES_IN]->(r:Region) RETURN c.id AS id, c.profile AS profile, c.kind AS kind, r.name AS region ORDER BY id")
labels = {f"{c['id']} [{c['kind']}] {c['profile']} - {c['region']}": c["id"] for c in cases}
pick = st.selectbox("Pilih kasus", list(labels))
if st.button("Analisis"):
    case_id = labels[pick]
    with st.expander("Fakta kasus"):
        st.table(run(drv, "MATCH (:Case {id:$c})-[:HAS_FACT]->(f:Fact) RETURN f.variable AS variable, f.value AS value ORDER BY variable", c=case_id))
        st.write("Dokumen dimiliki:", ", ".join(r["d"] for r in run(drv, "MATCH (:Case {id:$c})-[:HOLDS]->(d:Document) RETURN d.name AS d", c=case_id)) or "-")
    out = evaluate(drv, case_id)

    st.subheader("Q1/Q5 Bantuan yang bisa didapat, dasar hukum, instansi & prosedur")
    for a in out["entitled"]:
        nominal = f" - Rp{a['nominal']:,}".replace(",", ".") if a["nominal"] else ""
        with st.expander(f"{a['name']}{nominal}  [{a['modality']}]", expanded=True):
            st.write("**Instansi:** " + ("; ".join(a["agencies"]) or "tidak disebut di teks"))
            st.write(f"**Aturan {a['rule']}**")
            st.code(a["fol"], language=None)
            for s in a["sources"]:
                st.markdown(f"**{s['article']}**  [PDF]({s['url']})" if s["url"] else f"**{s['article']}**")
                st.caption(s["quote"])
            st.write("**Langkah:** " + (" -> ".join(a["steps"]) or "tidak diatur di sumber yang dikodekan"))
    if not out["entitled"]:
        st.write("Tidak ada bantuan yang terpenuhi.")

    st.subheader("Q2 Syarat yang belum terpenuhi")
    st.table(out["unmet"]) if out["unmet"] else st.write("-")
    st.subheader("Q3 Dokumen yang kurang (dan penggantinya)")
    st.table(out["missing_docs"]) if out["missing_docs"] else st.write("-")

st.divider()
st.subheader("Q4 Urutan perolehan dokumen")
docs = {r["name"]: r["id"] for r in run(drv, "MATCH (d:Document) RETURN d.id AS id, d.name AS name ORDER BY name")}
target = st.selectbox("Dokumen target", list(docs))
rows = document_order(drv, docs[target])
pre = [r for r in rows if r["prerequisite"]]
st.table(pre) if pre else st.write("Tidak ada dokumen prasyarat yang tercatat di sumber.")

st.subheader("Q6 Aturan yang berlaku untuk bencana, wilayah, dan tanggal")
types = [r["n"] for r in run(drv, "MATCH (t:DisasterType) RETURN t.name AS n ORDER BY n")]
regions = {r["name"]: r["id"] for r in run(drv, "MATCH (r:Region) RETURN r.id AS id, r.name AS name ORDER BY name")}
c1, c2, c3 = st.columns(3)
t = c1.selectbox("Jenis bencana", types, index=types.index("banjir"))
rg = c2.selectbox("Wilayah", list(regions))
dt = c3.text_input("Tanggal (YYYY-MM-DD)", "2026-03-10")
st.table(rules_for(drv, t, regions[rg], dt))
