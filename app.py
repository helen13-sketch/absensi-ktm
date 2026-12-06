"""
Sistem Absensi Berbasis KTM - backend Flask.
Jalankan:  python seed.py   (sekali, untuk data contoh)
           python app.py
"""
import hmac
import os
from datetime import datetime
from functools import wraps

from flask import Flask, Response, jsonify, render_template, request

import integrasi
import logika
from models import db, Dosen, Mahasiswa, Jadwal, KRS, Presensi, MataKuliah


def create_app(database_url=None):
    app = Flask(__name__)
    default_db = (
        "sqlite:////tmp/absensi.db"
        if os.environ.get("VERCEL")
        else "sqlite:///absensi.db"
    )
    app.config["SQLALCHEMY_DATABASE_URI"] = (
        database_url or os.environ.get("DATABASE_URL", default_db)
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)

    with app.app_context():
        db.create_all()
        if os.environ.get("VERCEL") and Mahasiswa.query.count() == 0:
            try:
                import seed
                if hasattr(seed, "seed"):
                    seed.seed()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # POST /api/tap  -> inti sistem (alur sesuai diagram sederhana)
    # body JSON: {"uid": "04A1B2C3", "waktu": "2026-12-07T08:05:00"}  (waktu opsional,
    #             dipakai untuk simulasi/pengujian; default = waktu sekarang)
    # ------------------------------------------------------------------
    @app.post("/api/tap")
    def tap():
        data = request.get_json(silent=True) or {}
        uid = (data.get("uid") or "").strip().upper()
        if not uid:
            return jsonify(sukses=False, pesan="UID KTM wajib diisi"), 400

        try:
            waktu = datetime.fromisoformat(data["waktu"]) if data.get("waktu") else datetime.now()
        except ValueError:
            return jsonify(sukses=False, pesan="Format waktu harus ISO 8601, contoh 2026-12-07T08:05:00"), 400

        # 1. Cocokkan UID dengan Master Data Mahasiswa
        mhs = Mahasiswa.query.filter_by(uid_ktm=uid).first()
        if not mhs:
            return jsonify(sukses=False, pesan="KTM tidak terdaftar"), 404

        # 2. Cari jadwal aktif dari mata kuliah yang diambil mahasiswa (KRS)
        jadwal_krs = (
            Jadwal.query.join(KRS, KRS.mata_kuliah_id == Jadwal.mata_kuliah_id)
            .filter(KRS.mahasiswa_id == mhs.id)
            .all()
        )
        aktif = next(
            (j for j in jadwal_krs
             if logika.jadwal_sedang_aktif(waktu, j.hari, j.jam_mulai, j.jam_selesai)),
            None,
        )
        if not aktif:
            return jsonify(sukses=False, pesan="Tidak ada kelas aktif untuk mahasiswa ini pada waktu tersebut"), 422

        # 3. Anti-duplikat
        sudah = Presensi.query.filter_by(
            mahasiswa_id=mhs.id, jadwal_id=aktif.id, tanggal=waktu.date()
        ).first()
        if sudah:
            return jsonify(sukses=False, pesan="Sudah absen pada pertemuan ini", status=sudah.status), 409

        # 4. Tentukan status & simpan
        status = logika.tentukan_status(waktu, aktif.jam_mulai)
        db.session.add(Presensi(
            mahasiswa_id=mhs.id, jadwal_id=aktif.id,
            tanggal=waktu.date(), waktu_tap=waktu, status=status,
        ))
        db.session.commit()

        # 5. Hitung rekap & Early Warning
        rekap = hitung_rekap(mhs, aktif.mata_kuliah_id)
        return jsonify(
            sukses=True,
            pesan=f"Presensi berhasil ({status})",
            mahasiswa={"nim": mhs.nim, "nama": mhs.nama},
            mata_kuliah=aktif.mata_kuliah.nama,
            status=status,
            waktu_tap=waktu.isoformat(),
            rekap=rekap,
        ), 201

    # ------------------------------------------------------------------
    # GET /api/rekap/<nim>  -> rekap kehadiran semua mata kuliah mahasiswa
    # ------------------------------------------------------------------
    @app.get("/api/rekap/<nim>")
    def rekap_mahasiswa(nim):
        mhs = Mahasiswa.query.filter_by(nim=nim).first()
        if not mhs:
            return jsonify(sukses=False, pesan="NIM tidak ditemukan"), 404
        mk_ids = [k.mata_kuliah_id for k in KRS.query.filter_by(mahasiswa_id=mhs.id)]
        return jsonify(
            sukses=True,
            mahasiswa={"nim": mhs.nim, "nama": mhs.nama},
            rekap=[hitung_rekap(mhs, mk_id) for mk_id in mk_ids],
        )

    # ------------------------------------------------------------------
    # GET /api/dosen/rekap  -> rekap semua mata kuliah untuk dashboard dosen
    # (prototipe: belum ada login, jadi semua dosen/matkul ditampilkan)
    # ------------------------------------------------------------------
    @app.get("/api/dosen/rekap")
    def rekap_dosen():
        hasil = []
        for mk in MataKuliah.query.order_by(MataKuliah.kode).all():
            daftar = (
                Mahasiswa.query.join(KRS, KRS.mahasiswa_id == Mahasiswa.id)
                .filter(KRS.mata_kuliah_id == mk.id)
                .order_by(Mahasiswa.nim).all()
            )
            baris = []
            for m in daftar:
                r = hitung_rekap(m, mk.id)
                r.pop("mata_kuliah")
                baris.append({"nim": m.nim, "nama": m.nama, **r})
            hasil.append({
                "mata_kuliah": mk.nama,
                "dosen": mk.dosen.nama,
                "total_pertemuan": baris[0]["total_pertemuan"] if baris else 0,
                "mahasiswa": baris,
            })
        return jsonify(sukses=True, data=hasil)

    # ------------------------------------------------------------------
    # Halaman web
    # ------------------------------------------------------------------
    @app.get("/")
    def halaman_tap():
        return render_template("tap.html", aktif="tap")

    @app.get("/portal")
    def halaman_portal():
        return render_template("portal.html", aktif="portal")

    @app.get("/dosen")
    def halaman_dosen():
        return render_template("dosen.html", aktif="dosen")

    # ==================================================================
    # LAPISAN INTEGRASI (API v1 ber-API key, impor & ekspor CSV)
    # Key dikirim lewat header  X-API-Key  (ganti nilainya lewat env API_KEY)
    # ==================================================================
    API_KEY = os.environ.get("API_KEY", "kunci-dev-ganti")

    def butuh_key(f):
        @wraps(f)
        def bungkus(*a, **k):
            if not hmac.compare_digest(request.headers.get("X-API-Key", ""), API_KEY):
                return jsonify(sukses=False, pesan="API key tidak valid"), 401
            return f(*a, **k)
        return bungkus

    def simpan_mahasiswa(valid, galat):
        tambah = ubah = 0
        for r in valid:
            m = Mahasiswa.query.filter_by(nim=r["nim"]).first()
            lain = Mahasiswa.query.filter_by(uid_ktm=r["uid_ktm"]).first()
            if lain and (not m or lain.id != m.id):
                galat.append({"baris": r["_baris"], "alasan": f"UID {r['uid_ktm']} sudah dipakai NIM {lain.nim}"})
            elif m:
                m.nama, m.prodi, m.uid_ktm = r["nama"], r["prodi"], r["uid_ktm"]
                ubah += 1
            else:
                db.session.add(Mahasiswa(nim=r["nim"], nama=r["nama"], prodi=r["prodi"], uid_ktm=r["uid_ktm"]))
                tambah += 1
            db.session.flush()
        return tambah, ubah

    def simpan_jadwal(valid, galat):
        tambah = ubah = 0
        for r in valid:
            d = Dosen.query.filter_by(nidn=r["nidn"]).first()
            if not d:
                d = Dosen(nidn=r["nidn"], nama=r["nama_dosen"])
                db.session.add(d)
                db.session.flush()
            mk = MataKuliah.query.filter_by(kode=r["kode_mk"]).first()
            if not mk:
                mk = MataKuliah(kode=r["kode_mk"], nama=r["nama_mk"], dosen_id=d.id)
                db.session.add(mk)
                db.session.flush()
            else:
                mk.nama, mk.dosen_id = r["nama_mk"], d.id
            ada = Jadwal.query.filter_by(mata_kuliah_id=mk.id, hari=r["hari"], jam_mulai=r["jam_mulai"]).first()
            if ada:
                ada.jam_selesai, ada.ruangan = r["jam_selesai"], r["ruangan"]
                ubah += 1
            else:
                db.session.add(Jadwal(mata_kuliah_id=mk.id, hari=r["hari"], jam_mulai=r["jam_mulai"],
                                      jam_selesai=r["jam_selesai"], ruangan=r["ruangan"]))
                tambah += 1
            db.session.flush()
        return tambah, ubah

    def simpan_krs(valid, galat):
        tambah = ubah = 0
        for r in valid:
            m = Mahasiswa.query.filter_by(nim=r["nim"]).first()
            mk = MataKuliah.query.filter_by(kode=r["kode_mk"]).first()
            if not m:
                galat.append({"baris": r["_baris"], "alasan": f"NIM {r['nim']} belum ada (impor mahasiswa dulu)"})
            elif not mk:
                galat.append({"baris": r["_baris"], "alasan": f"Kode MK {r['kode_mk']} belum ada (impor jadwal dulu)"})
            elif KRS.query.filter_by(mahasiswa_id=m.id, mata_kuliah_id=mk.id).first():
                ubah += 1   # sudah ada, dilewati
            else:
                db.session.add(KRS(mahasiswa_id=m.id, mata_kuliah_id=mk.id))
                tambah += 1
            db.session.flush()
        return tambah, ubah

    SIMPAN = {"mahasiswa": simpan_mahasiswa, "jadwal": simpan_jadwal, "krs": simpan_krs}

    @app.post("/api/v1/impor/<jenis>")
    @butuh_key
    def impor(jenis):
        if jenis not in integrasi.KOLOM:
            return jsonify(sukses=False, pesan="Jenis impor: mahasiswa, jadwal, atau krs"), 404
        berkas = request.files.get("file")
        teks = berkas.read().decode("utf-8-sig", errors="replace") if berkas else request.get_data(as_text=True)
        baris, galat = integrasi.baca_csv(teks, jenis)
        tambah = ubah = 0
        if not galat:
            valid, galat = integrasi.VALIDATOR[jenis](baris)
            tambah, ubah = SIMPAN[jenis](valid, galat)
            db.session.commit()
        return jsonify(sukses=not galat, jenis=jenis, ditambah=tambah, diperbarui_atau_dilewati=ubah,
                       ditolak=len(galat), detail_ditolak=sorted(galat, key=lambda g: g["baris"])), (200 if tambah or ubah or not galat else 422)

    @app.get("/api/v1/mahasiswa")
    @butuh_key
    def v1_mahasiswa():
        return jsonify(sukses=True, data=[
            {"nim": m.nim, "nama": m.nama, "prodi": m.prodi, "uid_ktm": m.uid_ktm}
            for m in Mahasiswa.query.order_by(Mahasiswa.nim)])

    @app.get("/api/v1/kehadiran/<kode_mk>")
    @butuh_key
    def v1_kehadiran(kode_mk):
        mk = MataKuliah.query.filter_by(kode=kode_mk).first()
        if not mk:
            return jsonify(sukses=False, pesan="Kode mata kuliah tidak ditemukan"), 404
        return jsonify(sukses=True, kode_mk=mk.kode, data=baris_kehadiran(mk))

    def baris_kehadiran(mk):
        daftar = (Mahasiswa.query.join(KRS, KRS.mahasiswa_id == Mahasiswa.id)
                  .filter(KRS.mata_kuliah_id == mk.id).order_by(Mahasiswa.nim).all())
        hasil = []
        for m in daftar:
            r = hitung_rekap(m, mk.id)
            hasil.append({"nim": m.nim, "nama": m.nama, "hadir": r["hadir"],
                          "total_pertemuan": r["total_pertemuan"], "persentase": r["persentase"],
                          "syarat_uas": "Belum memenuhi" if r["early_warning"] else "Memenuhi"})
        return hasil

    def kirim_csv(nama, header, baris):
        return Response(integrasi.buat_csv(header, baris), mimetype="text/csv",
                        headers={"Content-Disposition": f"attachment; filename={nama}"})

    @app.get("/api/v1/export/kehadiran.csv")
    @butuh_key
    def export_kehadiran():
        baris = []
        for mk in MataKuliah.query.order_by(MataKuliah.kode):
            for b in baris_kehadiran(mk):
                baris.append([mk.kode, b["nim"], b["nama"], b["hadir"], b["total_pertemuan"],
                              b["persentase"], b["syarat_uas"]])
        return kirim_csv("rekap_kehadiran.csv",
                         ["kode_mk", "nim", "nama", "hadir", "total_pertemuan", "persentase", "syarat_uas"], baris)

    @app.get("/api/v1/export/presensi.csv")
    @butuh_key
    def export_presensi():
        baris = [[p.jadwal.mata_kuliah.kode, p.mahasiswa.nim, p.tanggal.isoformat(),
                  p.waktu_tap.isoformat(), p.status]
                 for p in Presensi.query.order_by(Presensi.waktu_tap)]
        return kirim_csv("log_presensi.csv", ["kode_mk", "nim", "tanggal", "waktu_tap_iso8601", "status"], baris)

    @app.get("/integrasi")
    def halaman_integrasi():
        return render_template("integrasi.html", aktif="integrasi")

    def hitung_rekap(mhs, mk_id):
        """Persentase = pertemuan yang dihadiri / pertemuan yang sudah berlangsung."""
        mk = db.session.get(MataKuliah, mk_id)
        jadwal_ids = [j.id for j in mk.jadwal]
        # Pertemuan berlangsung = tanggal berbeda di mana minimal 1 mahasiswa sudah tap
        total = (
            db.session.query(Presensi.tanggal)
            .filter(Presensi.jadwal_id.in_(jadwal_ids))
            .distinct().count()
        )
        hadir = Presensi.query.filter(
            Presensi.mahasiswa_id == mhs.id, Presensi.jadwal_id.in_(jadwal_ids)
        ).count()
        persen = logika.hitung_persentase(hadir, total)
        return {
            "mata_kuliah": mk.nama,
            "hadir": hadir,
            "total_pertemuan": total,
            "persentase": persen,
            "early_warning": logika.perlu_peringatan_dini(persen),
        }

    return app


if __name__ == "__main__":
    create_app().run(debug=True)