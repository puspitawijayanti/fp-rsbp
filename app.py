"""Web app untuk korban bencana: jawab beberapa pertanyaan, lihat bantuan yang bisa didapat.

Jawaban pengguna dijadikan Case sementara di graf, dianalisis dengan mesin inferensi yang sama
(src.inference.evaluate), lalu dihapus lagi. Kasus uji C1-C8 tidak disentuh.
"""
import html
import uuid
from datetime import date

import streamlit as st

from src.db import get_driver, run
from src.inference import document_order, evaluate, rules_for

st.set_page_config(page_title="Hak Korban Bencana", page_icon=":material/volunteer_activism:", layout="centered")

# ------------------------------------------------------------------------------------------- teks untuk pengguna
DISASTER_LABELS = {
    "banjir": "Banjir",
    "banjir_bandang": "Banjir bandang / galodo",
    "tanah_longsor": "Tanah longsor",
    "gempa_bumi": "Gempa bumi",
    "tsunami": "Tsunami",
    "gunung_meletus": "Gunung meletus",
    "angin_topan": "Angin topan / puting beliung",
    "kekeringan": "Kekeringan",
    "bencana_nonalam": "Bencana nonalam (wabah, gagal teknologi)",
    "bencana_sosial": "Bencana sosial (konflik, teror)",
}

VICTIM = {
    "selamat": "Saya selamat, tapi terdampak (rumah, harta, atau pekerjaan)",
    "meninggal": "Anggota keluarga saya meninggal",
    "luka_berat": "Saya luka berat",
    "cacat": "Saya mengalami cacat fisik atau mental",
}

EXTRA = {
    "house_damaged": "Rumah saya rusak",
    "lost_livelihood": "Saya kehilangan mata pencaharian",
    "cause_construction_failure": "Bencana terjadi karena kegagalan konstruksi (mis. tanggul atau bendungan jebol)",
}

VULNERABLE = {
    "none": "Tidak ada",
    "bayi_balita_anak": "Bayi, balita, atau anak-anak",
    "ibu_hamil_menyusui": "Ibu hamil atau menyusui",
    "penyandang_cacat": "Penyandang disabilitas",
    "lansia": "Lanjut usia",
}

PHASE = {"tanggap_darurat": "Masih masa darurat", "pascabencana": "Sudah masa pemulihan"}

# (pemberi, judul singkat, penjelasan)
AID_COPY = {
    "A_KEB_DASAR_NAS": ("Pemerintah", "Bantuan kebutuhan dasar",
                        "Setiap orang yang terkena bencana berhak atas pemenuhan kebutuhan dasar."),
    "A_DARURAT_KEB_DASAR": ("BNPB / BPBD", "Bantuan masa tanggap darurat",
                            "Air bersih dan sanitasi, makanan, pakaian, layanan kesehatan, dukungan psikososial, "
                            "serta tempat penampungan selama status darurat berlaku."),
    "A_PRIORITAS_RENTAN": ("BPBD", "Didahulukan sebagai kelompok rentan",
                           "Anda didahulukan dalam penyelamatan, evakuasi, pengamanan, layanan kesehatan, "
                           "dan dukungan psikososial."),
    "A_GANTI_RUGI_KONSTRUKSI": ("Pihak yang bertanggung jawab", "Ganti kerugian akibat kegagalan konstruksi",
                                "Anda berhak atas ganti rugi bila bencana disebabkan kegagalan konstruksi. "
                                "Tata cara klaimnya belum diatur di peraturan yang dimuat di sini."),
    "A_DUKA_NAS": ("Pemerintah pusat (BNPB / BPBD)", "Santunan duka cita",
                   "Biaya pemakaman dan/atau uang duka, diberikan kepada ahli waris korban meninggal."),
    "A_CACAT_NAS": ("Pemerintah pusat (BNPB / BPBD)", "Santunan kecacatan",
                    "Untuk korban yang mengalami cacat fisik dan/atau mental akibat bencana."),
    "A_PINJAMAN_NAS": ("Pemerintah pusat (BNPB / BPBD)", "Pinjaman lunak untuk usaha",
                       "Kredit usaha produktif atau kredit barang modal untuk memulai kembali mata pencaharian."),
    "A_RUMAH_NAS": ("Pemerintah", "Bantuan perbaikan rumah",
                    "Diberikan pada tahap rehabilitasi, setelah masa tanggap darurat selesai. "
                    "Ini program pemerintah, bukan pembayaran otomatis."),
    "A_DUKA_BALI": ("Pemerintah Provinsi Bali", "Santunan kematian",
                    "Uang santunan untuk ahli waris korban meninggal."),
    "A_CACAT_BALI": ("Pemerintah Provinsi Bali", "Santunan kecacatan",
                     "Uang santunan untuk korban yang mengalami cacat fisik atau mental."),
    "A_LUKA_BERAT_BALI": ("Pemerintah Provinsi Bali", "Santunan luka berat",
                          "Uang santunan untuk korban yang mengalami luka berat."),
    "A_DUKA_KRW": ("Pemerintah Kabupaten Karawang", "Santunan duka cita",
                   "Biaya pemakaman dan/atau uang duka untuk ahli waris korban meninggal."),
    "A_CACAT_KRW": ("Pemerintah Kabupaten Karawang", "Santunan kecacatan",
                    "Untuk korban yang mengalami cacat fisik dan/atau mental."),
    "A_KEB_DASAR_KRW": ("Pemerintah Kabupaten Karawang", "Bantuan barang kebutuhan dasar",
                        "Tempat penampungan sementara, makanan, pakaian, air bersih dan sanitasi, layanan kesehatan."),
    "A_DUKA_TBN": ("Pemerintah Kabupaten Tabanan", "Santunan duka cita",
                   "Uang santunan untuk ahli waris korban meninggal, dicairkan setelah berkas administrasi lengkap."),
}

MODALITY = {
    "berhak": "Hak yang dijamin undang-undang",
    "diberikan": "Diberikan pemerintah",
    "program": "Program pemerintah",
    "prioritas": "Prioritas layanan",
}

# apa yang perlu dilakukan bila syarat ini belum terpenuhi
UNMET_COPY = {
    "data_verified": "Pastikan korban sudah didata dan diverifikasi. Laporkan ke kepala desa/lurah atau BPBD setempat.",
    "claimant_is_heir": "Santunan ini diberikan kepada ahli waris. Minta Surat Keterangan Ahli Waris dari kepala desa/lurah.",
    "phase": "Bantuan ini baru diberikan pada tahap pemulihan, setelah masa tanggap darurat selesai.",
    "emergency_declared": "Bantuan ini berlaku setelah pemerintah menetapkan status tanggap darurat.",
    "affected": "Anda perlu tercatat sebagai warga yang terdampak bencana.",
}

CASH = {"cash", "loan"}

# ------------------------------------------------------------------------------------------- gaya
st.html("""
<style>
  .block-container {padding-top: 2.2rem; padding-bottom: 4rem; max-width: 760px;}
  h1, h2, h3 {letter-spacing: -0.01em;}
  .eyebrow {font-size: .74rem; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: #C2410C;}
  .lede {font-size: 1.08rem; line-height: 1.6; color: #3B403C; margin: .4rem 0 1.2rem 0;}
  .howto {display: grid; grid-template-columns: repeat(3, 1fr); gap: 0; border-top: 2px solid #1F2420;
          border-bottom: 1px solid #E3DCCD; margin: .6rem 0 2.2rem 0;}
  .howto div {padding: .7rem .8rem .8rem 0; font-size: .9rem; line-height: 1.4; color: #3B403C;}
  .howto b {display: block; font-family: 'Fraunces', serif; font-size: 1.5rem; font-weight: 600; color: #C2410C;}
  .sec {display: flex; align-items: baseline; gap: .7rem; margin: 2rem 0 .3rem 0;
        border-bottom: 1px solid #E3DCCD; padding-bottom: .35rem;}
  .sec .no {font-family: 'Fraunces', serif; font-size: 1rem; color: #C2410C; font-weight: 600;}
  .sec .t {font-family: 'Fraunces', serif; font-size: 1.35rem; font-weight: 600; color: #1F2420;}
  .hint {font-size: .86rem; color: #6A6F68; margin: .2rem 0 .8rem 0;}
  .summary {background: #FFF4D6; border-left: 4px solid #C2410C; padding: 1.1rem 1.3rem; margin: 1.4rem 0 1rem 0;}
  .summary .big {font-family: 'Fraunces', serif; font-size: 1.6rem; line-height: 1.25; font-weight: 600;}
  .summary .meta {font-size: .9rem; color: #5A4A1F; margin-top: .45rem;}
  .group {font-size: .74rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: #6A6F68;
          margin: 1.6rem 0 .5rem 0;}
  .kicker {font-size: .78rem; color: #6A6F68; font-weight: 600;}
  .kicker span {color: #C2410C;}
  .aid-title {font-family: 'Fraunces', serif; font-size: 1.3rem; font-weight: 600; line-height: 1.25; margin: .15rem 0 .3rem 0;}
  .amount {font-family: 'Fraunces', serif; font-size: 1.15rem; font-weight: 600; margin: .1rem 0 .35rem 0;}
  .amount mark {background: linear-gradient(transparent 55%, #FFD95A 55%); padding: 0 .1em; color: inherit;}
  .amount small {font-family: 'Public Sans', sans-serif; font-size: .8rem; font-weight: 500; color: #6A6F68;}
  .desc {font-size: .95rem; line-height: 1.55; color: #3B403C; margin: 0 0 .6rem 0;}
  .docline {font-size: .86rem; padding: .45rem .65rem; border-radius: .3rem; margin-bottom: .2rem;}
  .docline.ok {background: #E6F2EA; color: #1E5B36;}
  .docline.warn {background: #FDEBDD; color: #8A2E07;}
  .docline.none {background: #F2EDE2; color: #5C605A;}
  .quote {border-left: 2px solid #D8CFBD; padding: .1rem .8rem; color: #4A4F49; font-size: .86rem; line-height: 1.5;
          margin: .2rem 0 .9rem 0;}
  .src {font-weight: 600; font-size: .86rem;}
  .todo {border-top: 1px solid #E3DCCD; padding: .7rem 0;}
  .todo .what {font-weight: 600;}
  .todo .why {font-size: .9rem; color: #3B403C; margin-top: .15rem;}
  .docnote {font-size: .82rem; line-height: 1.55; color: #6A6F68; margin: -0.85rem 0 .35rem 1.75rem;}
  .docnote b {color: #3B403C; font-weight: 600;}
  .foot {font-size: .8rem; color: #6A6F68; line-height: 1.5; margin-top: 2.5rem; border-top: 1px solid #E3DCCD;
         padding-top: .8rem;}
  @media (max-width: 640px) {.howto {grid-template-columns: 1fr;} .howto div {border-bottom: 1px solid #E3DCCD;}}
</style>
""")


def esc(x):
    return html.escape(str(x or ""))


def rupiah(n):
    return f"Rp{n:,}".replace(",", ".")


def section(no, title, hint=None):
    st.html(f"<div class='sec'><span class='no'>{no}</span><span class='t'>{esc(title)}</span></div>"
            + (f"<div class='hint'>{esc(hint)}</div>" if hint else ""))


# ------------------------------------------------------------------------------------------- koneksi dan data acuan
@st.cache_resource
def driver():
    return get_driver()


def connect():
    try:
        drv = driver()
        drv.verify_connectivity()
    except Exception as e:  # noqa: BLE001 - tampilkan pesan yang bisa dipahami, bukan traceback
        st.error("Tidak bisa terhubung ke database Neo4j.")
        st.markdown("Pastikan instance Neo4j sudah di-**Start** di Neo4j Desktop dan isi `.env` sudah benar, "
                    "lalu muat ulang halaman ini.")
        st.caption(f"Detail: {e}")
        st.stop()
    if not run(drv, "MATCH (r:Rule) RETURN count(r) AS n")[0]["n"]:
        st.error("Database masih kosong. Jalankan `python -m src.loader` dulu, lalu muat ulang halaman ini.")
        st.stop()
    return drv


@st.cache_data(ttl=600, show_spinner=False)
def reference(_drv):
    regions = run(_drv, """
        MATCH (r:Region) OPTIONAL MATCH (r)-[:WITHIN]->(p:Region)
        RETURN r.id AS id, r.name AS name, r.level AS level, p.id AS parent""")
    types = {r["n"] for r in run(_drv, "MATCH (t:DisasterType) RETURN t.name AS n")}
    local = [r["n"] for r in run(_drv, "MATCH (:Rule)-[:APPLIES_IN]->(r:Region) RETURN DISTINCT r.name AS n ORDER BY n")]
    docs = [r["id"] for r in run(_drv, "MATCH (d:Document) RETURN d.id AS id")]
    categories = {r["id"]: r["c"] for r in run(_drv, "MATCH (a:AidEntitlement) RETURN a.id AS id, a.category AS c")}
    examples = run(_drv, """
        MATCH (c:Case)-[:LIVES_IN]->(r:Region) WHERE coalesce(c.kind, '') <> 'web'
        MATCH (c)-[:EXPERIENCED]->(e:Event)-[:OF_TYPE]->(t:DisasterType)
        OPTIONAL MATCH (c)-[:HOLDS]->(d:Document)
        WITH c, r, e, t, collect(d.id) AS docs
        MATCH (c)-[:HAS_FACT]->(f:Fact)
        RETURN c.id AS id, c.profile AS profile, r.id AS region, t.name AS type, toString(e.date) AS date, docs,
               collect([f.variable, f.value]) AS facts
        ORDER BY id""")
    # pilihan wilayah: kabupaten per provinsi, lalu "daerah lain di provinsi itu", lalu "daerah lain di Indonesia"
    by_id = {r["id"]: r for r in regions}
    options = {}
    for p in sorted((r for r in regions if r["level"] == "province"), key=lambda r: r["name"]):
        for d in sorted((r for r in regions if r["parent"] == p["id"]), key=lambda r: r["name"]):
            options[d["id"]] = f"{d['name'].split(' (')[0]}, {p['name']}"
        options[p["id"]] = f"Daerah lain di {p['name']}"
    options["__other__"] = "Daerah lain di Indonesia"
    type_options = [t for t in DISASTER_LABELS if t in types]
    return {"regions": options, "region_names": {k: v["name"] for k, v in by_id.items()}, "types": type_options,
            "local": local, "docs": docs, "categories": categories, "examples": {e["id"]: e for e in examples}}


# ------------------------------------------------------------------------------------------- jawaban -> fakta
def init(key, value):
    if key not in st.session_state:
        st.session_state[key] = value


def answers_to_facts(ss):
    victim = ss.get("q_victim") or "selamat"
    extra = ss.get("q_extra") or []
    return {
        "affected": "true",
        "emergency_declared": "true" if ss.get("q_emergency") == "Sudah" else "false",
        "victim_status": victim if victim in ("meninggal", "luka_berat") else "selamat",
        "claimant_is_heir": "true" if victim == "meninggal" and ss.get("q_heir") == "Ya" else "false",
        "disability": "true" if victim == "cacat" else "false",
        "lost_livelihood": "true" if "lost_livelihood" in extra else "false",
        "house_damaged": "true" if "house_damaged" in extra else "false",
        "cause_construction_failure": "true" if "cause_construction_failure" in extra else "false",
        "phase": ss.get("q_phase") or "tanggap_darurat",
        "data_verified": "true" if ss.get("q_verified") == "Sudah" else "false",
        "vulnerable_group": ss.get("q_vulnerable") or "none",
    }


def fill_from_example(examples, all_docs):
    """Isi formulir dengan fakta salah satu kasus uji (C1-C8)."""
    cid = st.session_state.get("example")
    if not cid or cid not in examples:
        return
    c = examples[cid]
    f = dict(c["facts"])
    ss = st.session_state
    ss.q_region = c["region"]
    ss.q_type = c["type"]
    ss.q_date = date.fromisoformat(c["date"])
    if f.get("victim_status") in ("meninggal", "luka_berat"):
        ss.q_victim = f["victim_status"]
    else:
        ss.q_victim = "cacat" if f.get("disability") == "true" else "selamat"
    ss.q_heir = "Ya" if f.get("claimant_is_heir") == "true" else "Tidak"
    ss.q_extra = [k for k in EXTRA if f.get(k) == "true"]
    ss.q_vulnerable = f.get("vulnerable_group", "none")
    ss.q_emergency = "Sudah" if f.get("emergency_declared") == "true" else "Belum"
    ss.q_phase = f.get("phase", "tanggap_darurat")
    ss.q_verified = "Sudah" if f.get("data_verified") == "true" else "Belum"
    for d in all_docs:
        ss[f"doc_{d}"] = d in c["docs"]
    ss.submitted = True


# ------------------------------------------------------------------------------------------- analisis
DOCS_Q = """
UNWIND $aids AS aid
MATCH (a:AidEntitlement {id:aid})-[:REQUIRES_DOC]->(d:Document)
OPTIONAL MATCH (d)-[:ISSUED_BY]->(ag:Agency)
OPTIONAL MATCH (pre:Document)-[:PREREQUISITE_OF]->(d)
OPTIONAL MATCH (d)-[s:SUBSTITUTABLE_BY]->(alt:Document) WHERE aid IN s.aids
RETURN aid, d.id AS doc, d.name AS name, d.instruction AS instruction, d.category AS category,
       ag.name AS issued_by, collect(DISTINCT pre.name) AS needs_first,
       [x IN collect(DISTINCT alt) | {id: x.id, name: x.name}] AS alts
"""


def analyse(drv, facts, region, dtype, when, held):
    """Buat Case sementara dari jawaban, jalankan evaluate(), ambil daftar dokumen, lalu hapus Case itu."""
    cid = "WEB-" + uuid.uuid4().hex[:12]
    try:
        run(drv, """
            CREATE (c:Case {id:$cid, profile:'jawaban dari web', kind:'web'})
            CREATE (e:Event {id:$eid, name:'kejadian dari web', date:date($when)})
            CREATE (c)-[:EXPERIENCED]->(e)
            WITH c, e MATCH (t:DisasterType {name:$t}) CREATE (e)-[:OF_TYPE]->(t)""",
            cid=cid, eid=cid + "-EV", when=when.isoformat(), t=dtype)
        if region:
            run(drv, "MATCH (c:Case {id:$cid})-[:EXPERIENCED]->(e), (r:Region {id:$r}) "
                     "CREATE (c)-[:LIVES_IN]->(r), (e)-[:OCCURRED_IN]->(r)", cid=cid, r=region)
        run(drv, "MATCH (c:Case {id:$cid}) UNWIND $facts AS f CREATE (c)-[:HAS_FACT]->(:Fact {variable:f[0], value:f[1]})",
            cid=cid, facts=[[k, v] for k, v in facts.items()])
        run(drv, "MATCH (c:Case {id:$cid}) UNWIND $docs AS d MATCH (x:Document {id:d}) CREATE (c)-[:HOLDS]->(x)",
            cid=cid, docs=held)
        out = evaluate(drv, cid)
        docs = run(drv, DOCS_Q, aids=[a["aid"] for a in out["entitled"]])
    finally:
        run(drv, """
            MATCH (c:Case {id:$cid})
            OPTIONAL MATCH (c)-[:HAS_FACT]->(f:Fact)
            OPTIONAL MATCH (c)-[:EXPERIENCED]->(e:Event)
            DETACH DELETE c, f, e""", cid=cid)
    return out, docs


# ------------------------------------------------------------------------------------------- halaman
drv = connect()
ref = reference(drv)
ss = st.session_state

# ?case=C6 di URL: isi formulir dengan kasus uji itu (sekali saja)
qp = st.query_params.get("case")
if qp in ref["examples"] and ss.get("_qp_done") != qp:
    ss.example = qp
    fill_from_example(ref["examples"], ref["docs"])
    ss._qp_done = qp

init("q_region", None)
init("q_type", None)
init("q_date", date.today())
init("q_victim", "selamat")
init("q_extra", [])
init("q_vulnerable", "none")
init("q_emergency", "Sudah")
init("q_phase", "tanggap_darurat")
init("q_verified", "Belum")
init("submitted", False)

st.html("<div class='eyebrow'>Panduan hak korban bencana</div>")
st.title("Bantuan apa yang bisa Anda dapatkan setelah bencana?")
st.html("""
<p class='lede'>Jawab beberapa pertanyaan tentang kejadian yang Anda alami. Kami mencocokkannya dengan
undang-undang dan peraturan daerah, lalu menunjukkan bantuan yang bisa Anda minta, dokumen yang perlu disiapkan,
dan ke mana harus mengurusnya.</p>
<div class='howto'>
  <div><b>1</b>Ceritakan kejadiannya</div>
  <div><b>2</b>Lihat bantuan yang bisa Anda minta</div>
  <div><b>3</b>Siapkan dokumennya</div>
</div>
""")

ex_ids = list(ref["examples"])
st.selectbox(
    "Ingin mencoba dulu? Pilih contoh kasus untuk mengisi formulir secara otomatis.",
    ex_ids, index=None, key="example", placeholder="Pilih contoh kasus (opsional)",
    format_func=lambda i: f"{i} · {ref['examples'][i]['profile']}",
    on_change=fill_from_example, args=(ref["examples"], ref["docs"]),
)

# ---- 1. kejadian
section("01", "Tentang kejadiannya")
st.selectbox("Di mana Anda tinggal?", list(ref["regions"]), key="q_region",
             format_func=ref["regions"].get, placeholder="Pilih daerah")
if ref["local"]:
    st.caption("Peraturan daerah yang sudah dimuat: " + ", ".join(ref["local"])
               + ". Untuk daerah lain, yang dipakai adalah aturan nasional.")
c1, c2 = st.columns([3, 2])
c1.selectbox("Jenis bencana", ref["types"], key="q_type", format_func=DISASTER_LABELS.get, placeholder="Pilih jenis bencana")
c2.date_input("Tanggal kejadian", key="q_date", format="DD/MM/YYYY", max_value=date.today())

# ---- 2. kondisi
section("02", "Apa yang Anda alami?")
st.radio("Kondisi korban", list(VICTIM), key="q_victim", format_func=VICTIM.get, label_visibility="collapsed")
if ss.q_victim == "meninggal":
    init("q_heir", "Ya")
    st.segmented_control("Apakah Anda ahli waris korban (keluarga yang berhak menerima santunan)?",
                         ["Ya", "Tidak"], key="q_heir")
st.pills("Ada lagi yang Anda alami? Pilih semua yang sesuai.", list(EXTRA), key="q_extra",
         selection_mode="multi", format_func=EXTRA.get)
st.selectbox("Apakah Anda termasuk kelompok berikut?", list(VULNERABLE), key="q_vulnerable", format_func=VULNERABLE.get)

# ---- 3. status penanganan
section("03", "Bagaimana penanganannya sekarang?", "Kalau tidak tahu, tanyakan ke kepala desa/lurah atau posko BPBD.")
st.segmented_control("Apakah pemerintah sudah menetapkan status tanggap darurat?", ["Sudah", "Belum"], key="q_emergency")
st.segmented_control("Sekarang tahap apa?", list(PHASE), key="q_phase", format_func=PHASE.get)
st.segmented_control("Apakah korban sudah didata dan diverifikasi petugas?", ["Sudah", "Belum"], key="q_verified")

ready = ss.q_region is not None and ss.q_type is not None
st.write("")
if st.button("Lihat bantuan untuk saya", type="primary", disabled=not ready, width="stretch"):
    ss.submitted = True
if not ready:
    st.caption("Pilih daerah dan jenis bencana dulu.")

if not (ss.submitted and ready):
    st.html("<div class='foot'>Informasi ini bersifat awal dan bukan nasihat hukum. Keputusan akhir ada di BPBD, "
            "Dinas Sosial, atau instansi berwenang.</div>")
    st.stop()

# ------------------------------------------------------------------------------------------- hasil
region = None if ss.q_region == "__other__" else ss.q_region
held = [d for d in ref["docs"] if ss.get(f"doc_{d}")]
with st.spinner("Mencocokkan dengan peraturan..."):
    out, doc_rows = analyse(drv, answers_to_facts(ss), region, ss.q_type, ss.q_date, held)

missing = {(m["aid"], m["doc"]) for m in out["missing_docs"]}
docs_by_aid = {}
for r in doc_rows:
    docs_by_aid.setdefault(r["aid"], []).append(r)


def title_of(aid_id, fallback=""):
    return AID_COPY.get(aid_id, ("", fallback))[1] or fallback


def giver_of(aid_id):
    return AID_COPY.get(aid_id, ("", "", ""))[0]


def short_label(aid_id):
    """'Santunan duka cita (Pemkab Tabanan)' - nama pendek untuk daftar dokumen."""
    giver = (giver_of(aid_id).replace("Pemerintah Provinsi", "Pemprov").replace("Pemerintah Kabupaten", "Pemkab")
             .replace("Pemerintah pusat (BNPB / BPBD)", "pusat"))
    return f"{title_of(aid_id)} ({giver})" if giver else title_of(aid_id)


# dokumen unik untuk daftar centang
checklist = {}
for r in doc_rows:
    item = checklist.setdefault(r["doc"], {**r, "for": []})
    item["for"].append(short_label(r["aid"]))
    for alt in r["alts"]:
        a = checklist.setdefault(alt["id"], {"doc": alt["id"], "name": alt["name"], "instruction": None,
                                             "category": "identity", "issued_by": None, "needs_first": [], "for": []})
        a.setdefault("replaces", {}).setdefault(short_label(r["aid"]), []).append(r["name"])

entitled = out["entitled"]
n_missing_docs = len({m["doc"] for m in out["missing_docs"]})
unmet_by_aid = {}
for u in out["unmet"]:
    unmet_by_aid.setdefault(u["aid"], {"name": u["aid_name"], "vars": []})["vars"].append(u["variable"])

section("04", "Hasil untuk Anda")
meta = []
if n_missing_docs:
    meta.append(f"{n_missing_docs} dokumen masih perlu disiapkan")
if unmet_by_aid:
    meta.append(f"{len(unmet_by_aid)} bantuan lagi bisa didapat setelah syaratnya diurus")
st.html(f"""
<div class='summary'>
  <div class='big'>Anda kemungkinan bisa mendapatkan {len(entitled)} jenis bantuan.</div>
  <div class='meta'>{esc(' · '.join(meta) or 'Semua dokumen yang disebut peraturan sudah Anda centang.')}</div>
</div>""")


def aid_card(a):
    giver, title, desc = AID_COPY.get(a["aid"], ("", a["name"], ""))
    rows = docs_by_aid.get(a["aid"], [])
    miss = [r["name"] for r in rows if (a["aid"], r["doc"]) in missing]
    if not rows:
        docline = "<div class='docline none'>Peraturan tidak menyebut dokumen khusus. Pastikan Anda terdata sebagai korban.</div>"
    elif miss:
        docline = (f"<div class='docline warn'><b>Kurang {len(miss)} dari {len(rows)} dokumen:</b> "
                   f"{esc(', '.join(miss))}</div>")
    else:
        docline = f"<div class='docline ok'><b>Dokumen lengkap</b> ({len(rows)} dokumen)</div>"
    amount = (f"<div class='amount'><mark>{rupiah(a['nominal'])}</mark> <small>per korban</small></div>"
              if a["nominal"] else "")
    with st.container(border=True):
        st.html(f"""
          <div class='kicker'>{esc(giver)} · <span>{esc(MODALITY.get(a['modality'], a['modality']))}</span></div>
          <div class='aid-title'>{esc(title)}</div>{amount}
          <p class='desc'>{esc(desc)}</p>{docline}""")
        with st.expander("Cara mengurus"):
            if a["steps"]:
                st.markdown("\n".join(f"{i}. {s}" for i, s in enumerate(a["steps"], 1)))
            else:
                st.markdown("Tata caranya tidak diatur di peraturan yang dimuat. Tanyakan ke BPBD setempat.")
            if a["agencies"]:
                st.markdown("**Instansi yang terlibat:** " + "; ".join(a["agencies"]))
        with st.expander("Dasar hukum"):
            for s in a["sources"]:
                link = f" · <a href='{esc(s['url'])}' target='_blank'>buka PDF</a>" if s["url"] else ""
                st.html(f"<div class='src'>{esc(s['article'])}{link}</div><div class='quote'>{esc(s['quote'])}</div>")
            st.caption(f"Aturan {a['rule']} · {a['fol']}")


cash = sorted((a for a in entitled if ref["categories"].get(a["aid"]) in CASH), key=lambda a: -(a["nominal"] or 0))
other = [a for a in entitled if ref["categories"].get(a["aid"]) not in CASH]
if cash:
    st.html("<div class='group'>Santunan dan bantuan uang</div>")
    for a in cash:
        aid_card(a)
if other:
    st.html("<div class='group'>Barang, layanan, dan program</div>")
    for a in other:
        aid_card(a)

# ---- yang belum, tapi bisa diurus
if unmet_by_aid:
    section("05", "Belum bisa sekarang, tapi bisa diurus")
    for aid, u in unmet_by_aid.items():
        todo = " ".join(UNMET_COPY.get(v, f"Syarat '{v}' belum terpenuhi.") for v in u["vars"])
        st.html(f"<div class='todo'><div class='what'>{esc(title_of(aid, u['name']))} "
                f"<span class='kicker'>· {esc(giver_of(aid))}</span></div><div class='why'>{esc(todo)}</div></div>")

# ---- daftar dokumen
if checklist:
    section("06" if unmet_by_aid else "05", "Dokumen yang perlu disiapkan",
            "Centang dokumen yang sudah Anda punya. Daftar bantuan di atas langsung diperbarui.")
    def doc_item(d):
        lines = []
        if d["for"]:
            lines.append(f"<b>Untuk</b> {esc(', '.join(d['for']))}")
        if d.get("issued_by") and d["category"] != "decision":
            lines.append(f"<b>Minta ke</b> {esc(d['issued_by'])}")
        if d["needs_first"]:
            lines.append(f"<b>Urus dulu</b> {esc(', '.join(d['needs_first']))}")
        for aid_label, names in d.get("replaces", {}).items():
            lines.append(f"<b>Bisa menggantikan</b> {esc(' dan '.join(names))}, khusus untuk {esc(aid_label)}")
        st.checkbox(d["name"], key=f"doc_{d['doc']}", help=d.get("instruction"))
        st.html(f"<div class='docnote'>{'<br>'.join(lines)}</div>")

    yours = sorted((d for d in checklist.values() if d["category"] != "decision"), key=lambda d: (-len(d["for"]), d["name"]))
    gov = sorted((d for d in checklist.values() if d["category"] == "decision"), key=lambda d: d["name"])
    for d in yours:
        doc_item(d)
    if gov:
        st.html("<div class='group'>Diterbitkan pemerintah setelah berkas Anda lengkap</div>"
                "<div class='hint'>Anda tidak membuatnya sendiri. Centang kalau keputusannya sudah terbit.</div>")
        for d in gov:
            doc_item(d)

# ---- untuk pendamping
st.write("")
with st.expander("Untuk pendamping dan petugas"):
    t1, t2 = st.tabs(["Aturan yang dipakai", "Urutan mengurus dokumen"])
    with t1:
        rows = rules_for(drv, ss.q_type, region or "", ss.q_date.isoformat())
        st.caption(f"Aturan untuk {DISASTER_LABELS.get(ss.q_type)} di {ref['regions'][ss.q_region]} "
                   f"pada {ss.q_date:%d/%m/%Y} (Q6).")
        st.dataframe([{"aturan": r["rule"], "isi": r["name"], "peraturan": ", ".join(r["regulations"]),
                       "berlaku": r["in_force_on_date"]} for r in rows], hide_index=True, width="stretch")
    with t2:
        targets = {r["id"]: r["name"] for r in run(drv, """
            MATCH (:Document)-[:PREREQUISITE_OF]->(d:Document) RETURN DISTINCT d.id AS id, d.name AS name ORDER BY name""")}
        target = st.selectbox("Dokumen tujuan", list(targets), format_func=targets.get)
        steps = [r for r in document_order(drv, target) if r["prerequisite"]]
        depths = sorted({r["depth"] for r in steps}, reverse=True)
        for i, dep in enumerate(depths, 1):
            st.markdown(f"**Tahap {i}** (bisa bersamaan): " + ", ".join(r["prerequisite"] for r in steps if r["depth"] == dep))
        st.markdown(f"**Terakhir:** {targets[target]}")

st.html("""<div class='foot'>Informasi ini bersifat awal dan bukan nasihat hukum. Keputusan akhir ada di BPBD,
Dinas Sosial, atau instansi berwenang. Sumber: UU 24/2007, PP 22/2008, Pergub Bali 4/2012, Perbup Karawang 75/2015,
Perbup Tabanan 9/2017.</div>""")
