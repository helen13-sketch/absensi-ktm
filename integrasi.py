"""
Lapisan integrasi: baca + validasi CSV (format standar) dan buat CSV ekspor.
Murni tanpa database, jadi mudah diuji. Format kolom bisa disesuaikan di KOLOM
begitu contoh ekspor SIAKAD/Edlink kampus tersedia.
"""
import csv
import io
from datetime import datetime

KOLOM = {
    "mahasiswa": ["nim", "nama", "prodi", "uid_ktm"],
    "jadwal": ["kode_mk", "nama_mk", "nidn", "nama_dosen", "hari", "jam_mulai", "jam_selesai", "ruangan"],
    "krs": ["nim", "kode_mk"],
}
HARI_VALID = {"senin": "Senin", "selasa": "Selasa", "rabu": "Rabu", "kamis": "Kamis",
              "jumat": "Jumat", "sabtu": "Sabtu", "minggu": "Minggu"}


def baca_csv(teks, jenis):
    """Return (baris, galat). Mendukung pemisah ',' dan ';' (Excel Indonesia)."""
    teks = teks.lstrip("\ufeff")
    awal = teks.splitlines()[0] if teks.strip() else ""
    delim = ";" if awal.count(";") > awal.count(",") else ","
    pembaca = csv.DictReader(io.StringIO(teks), delimiter=delim)
    header = [(h or "").strip().lower() for h in (pembaca.fieldnames or [])]
    kurang = [k for k in KOLOM[jenis] if k not in header]
    if kurang:
        return [], [{"baris": 1, "alasan": "Kolom wajib tidak ada: " + ", ".join(kurang)}]
    baris = []
    for no, r in enumerate(pembaca, start=2):
        bersih = {(k or "").strip().lower(): (v.strip() if isinstance(v, str) else "") for k, v in r.items()}
        if any(bersih.values()):
            bersih["_baris"] = no
            baris.append(bersih)
    return baris, []


def parse_jam(s):
    return datetime.strptime(s.replace(".", ":"), "%H:%M").time()


def validasi_mahasiswa(baris):
    valid, galat, nim_ada, uid_ada = [], [], {}, {}
    for r in baris:
        nim, uid = r["nim"], r["uid_ktm"].upper()
        if not (nim and r["nama"] and uid):
            galat.append({"baris": r["_baris"], "alasan": "NIM, nama, dan UID KTM wajib diisi"})
        elif nim in nim_ada:
            galat.append({"baris": r["_baris"], "alasan": f"NIM {nim} ganda (sama dengan baris {nim_ada[nim]})"})
        elif uid in uid_ada:
            galat.append({"baris": r["_baris"], "alasan": f"UID {uid} ganda (sudah dipakai NIM {uid_ada[uid]})"})
        else:
            nim_ada[nim], uid_ada[uid] = r["_baris"], nim
            valid.append({**r, "uid_ktm": uid})
    return valid, galat


def validasi_jadwal(baris):
    valid, galat = [], []
    for r in baris:
        hari = HARI_VALID.get(r["hari"].lower())
        try:
            mulai, selesai = parse_jam(r["jam_mulai"]), parse_jam(r["jam_selesai"])
        except ValueError:
            galat.append({"baris": r["_baris"], "alasan": "Format jam harus HH:MM"})
            continue
        if not (r["kode_mk"] and r["nama_mk"] and r["nidn"] and r["nama_dosen"]):
            galat.append({"baris": r["_baris"], "alasan": "Kode MK, nama MK, NIDN, dan nama dosen wajib diisi"})
        elif not hari:
            galat.append({"baris": r["_baris"], "alasan": f"Hari '{r['hari']}' tidak dikenal"})
        elif mulai >= selesai:
            galat.append({"baris": r["_baris"], "alasan": "Jam mulai harus lebih awal dari jam selesai"})
        else:
            valid.append({**r, "hari": hari, "jam_mulai": mulai, "jam_selesai": selesai})
    return valid, galat


def validasi_krs(baris):
    valid, galat = [], []
    for r in baris:
        if r["nim"] and r["kode_mk"]:
            valid.append(r)
        else:
            galat.append({"baris": r["_baris"], "alasan": "NIM dan kode MK wajib diisi"})
    return valid, galat


VALIDATOR = {"mahasiswa": validasi_mahasiswa, "jadwal": validasi_jadwal, "krs": validasi_krs}


def buat_csv(header, baris):
    """CSV ekspor (UTF-8 dengan BOM agar terbuka rapi di Excel)."""
    buf = io.StringIO()
    penulis = csv.writer(buf)
    penulis.writerow(header)
    penulis.writerows(baris)
    return "\ufeff" + buf.getvalue()
