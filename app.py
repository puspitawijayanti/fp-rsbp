import streamlit as st
from src.db import run, get_driver
from src.inference import evaluate, document_order, rules_for

st.set_page_config(page_title="Disaster Aid KBS", page_icon=":material/shield:", layout="wide")

st.markdown(
    """
    <style>
      .block-container {padding-top: 2rem; max-width: 1150px;}
      .tag {display:inline-block; padding:2px 10px; border-radius:999px; font-size:.78rem; font-weight:600; margin-right:6px;}
      .tag-berhak {background:#dcefe3; color:#17603a;} .tag-diberikan {background:#dde8f7; color:#1d4f91;}
      .tag-program {background:#fdf0d5; color:#8a5a00;} .tag-prioritas {background:#eadcf7; color:#5b2a8c;}
      .tag-nom {background:#f1f1f1; color:#333;}
      .quote {border-left:3px solid #c9d3e0; padding:2px 12px; color:#444; font-size:.88rem; margin:4px 0 10px 0;}
      .src {font-weight:600; font-size:.9rem;}
      .muted {color:#6b7280; font-size:.85rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Bantuan bencana: apa yang bisa diklaim?")
st.caption("Informasi awal berbasis regulasi, bukan nasihat hukum. Kelayakan akhir ditetapkan BPBD, Dinsos, atau instansi berwenang.")


@st.cache_resource
def driver():
    return get_driver()


drv = driver()

cases = run(drv, "MATCH (c:Case)-[:LIVES_IN]->(r:Region) RETURN c.id AS id, c.profile AS profile, c.kind AS kind, r.name AS region ORDER BY id")
labels = {f"{c['id']} · {c['profile']}": c for c in cases}
names = list(labels)
qp = st.query_params.get("case")
default = next((i for i, n in enumerate(names) if qp and n.startswith(qp + " ")), 0)

tab_case, tab_docs, tab_rules = st.tabs(["Analisis kasus", "Urutan dokumen (Q4)", "Aturan berlaku (Q6)"])

with tab_case:
    pick = st.selectbox("Kasus", names, index=default)
    case = labels[pick]
    run_it = st.button("Analisis", type="primary") or bool(qp)
    if run_it:
        out = evaluate(drv, case["id"])
        facts = run(drv, "MATCH (:Case {id:$c})-[:HAS_FACT]->(f:Fact) RETURN f.variable AS variable, f.value AS value ORDER BY variable", c=case["id"])
        held = [r["d"] for r in run(drv, "MATCH (:Case {id:$c})-[:HOLDS]->(d:Document) RETURN d.name AS d ORDER BY d", c=case["id"])]
        st.markdown(
            f"<span class='muted'>{case['region']} &nbsp;·&nbsp; jenis kasus: <b>{case['kind']}</b></span>",
            unsafe_allow_html=True,
        )
        m1, m2, m3 = st.columns(3)
        m1.metric("Bantuan yang berhak", len(out["entitled"]))
        m2.metric("Syarat belum terpenuhi", len(out["unmet"]))
        m3.metric("Dokumen kurang", len(out["missing_docs"]))

        with st.expander("Fakta kasus dan dokumen yang dimiliki"):
            c1, c2 = st.columns(2)
            c1.dataframe(facts, hide_index=True, use_container_width=True)
            c2.write("**Dokumen dimiliki**")
            c2.write("\n".join(f"- {h}" for h in held) if held else "Belum ada")

        st.subheader("Bantuan, dasar hukum, instansi, prosedur (Q1, Q5)")
        for a in out["entitled"]:
            with st.container(border=True):
                nominal = f"<span class='tag tag-nom'>Rp{a['nominal']:,}</span>".replace(",", ".") if a["nominal"] else ""
                st.markdown(
                    f"**{a['name']}** &nbsp; <span class='tag tag-{a['modality']}'>{a['modality']}</span>{nominal}",
                    unsafe_allow_html=True,
                )
                left, right = st.columns([3, 2])
                with left:
                    for s in a["sources"]:
                        link = f" · <a href='{s['url']}' target='_blank'>PDF</a>" if s["url"] else ""
                        st.markdown(f"<div class='src'>{s['article']}{link}</div>", unsafe_allow_html=True)
                        st.markdown(f"<div class='quote'>{s['quote']}</div>", unsafe_allow_html=True)
                with right:
                    st.markdown(f"**Aturan {a['rule']}**")
                    st.code(a["fol"], language=None, wrap_lines=True)
                    st.markdown("**Instansi**")
                    st.write("\n".join(f"- {x}" for x in a["agencies"]) or "tidak disebut di teks")
                    st.markdown("**Langkah**")
                    st.write("\n".join(f"{i}. {x}" for i, x in enumerate(a["steps"], 1)) or "tidak diatur di sumber yang dikodekan")
        if not out["entitled"]:
            st.info("Tidak ada bantuan yang terpenuhi untuk kasus ini.")

        left, right = st.columns(2)
        with left:
            st.subheader("Syarat belum terpenuhi (Q2)")
            if out["unmet"]:
                st.dataframe(
                    [{"bantuan": u["aid_name"], "aturan": u["rule"], "syarat": u["variable"], "seharusnya": u["required"]} for u in out["unmet"]],
                    hide_index=True, use_container_width=True,
                )
            else:
                st.success("Semua syarat terpenuhi.")
        with right:
            st.subheader("Dokumen kurang (Q3)")
            if out["missing_docs"]:
                st.dataframe(
                    [{"bantuan": m["aid"], "dokumen": m["name"], "pengganti": ", ".join(m["substitutes"]) or "-", "diterbitkan oleh": m["issued_by"] or "-"} for m in out["missing_docs"]],
                    hide_index=True, use_container_width=True,
                )
            else:
                st.success("Tidak ada dokumen yang kurang.")

with tab_docs:
    docs = {r["name"]: r["id"] for r in run(drv, "MATCH (d:Document) RETURN d.id AS id, d.name AS name ORDER BY name")}
    target = st.selectbox("Dokumen target", list(docs), index=list(docs).index("Keputusan Bupati Karawang") if "Keputusan Bupati Karawang" in docs else 0)
    rows = [r for r in document_order(drv, docs[target]) if r["prerequisite"]]
    if rows:
        for depth in sorted({r["depth"] for r in rows}, reverse=True):
            step = [r["prerequisite"] for r in rows if r["depth"] == depth]
            st.markdown(f"**Tahap {max(r['depth'] for r in rows) - depth + 1}** (bisa paralel): " + " · ".join(step))
        st.markdown(f"**Terakhir:** {target}")
    else:
        st.info("Tidak ada dokumen prasyarat yang tercatat di sumber.")

with tab_rules:
    types = [r["n"] for r in run(drv, "MATCH (t:DisasterType) RETURN t.name AS n ORDER BY n")]
    regions = {r["name"]: r["id"] for r in run(drv, "MATCH (r:Region) RETURN r.id AS id, r.name AS name ORDER BY name")}
    c1, c2, c3 = st.columns(3)
    t = c1.selectbox("Jenis bencana", types, index=types.index("banjir"))
    rg = c2.selectbox("Wilayah", list(regions), index=list(regions).index("Kabupaten Tabanan") if "Kabupaten Tabanan" in regions else 0)
    dt = c3.text_input("Tanggal (YYYY-MM-DD)", "2026-04-05")
    rows = rules_for(drv, t, regions[rg], dt)
    st.dataframe(
        [{"aturan": r["rule"], "nama": r["name"], "regulasi": ", ".join(r["regulations"]), "berlaku pada tanggal": r["in_force_on_date"], "regulasi diganti": r["regulation_replaced"]} for r in rows],
        hide_index=True, use_container_width=True,
    )
