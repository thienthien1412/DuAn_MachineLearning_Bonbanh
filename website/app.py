
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from flask import Flask, jsonify, render_template, request


THU_MUC_DU_AN = Path(__file__).resolve().parent.parent
THU_MUC_BAN_GIAO = THU_MUC_DU_AN / "ban_giao_chuong6"
DUONG_DAN_DU_LIEU = (
    THU_MUC_DU_AN / "data" / "processed" / "bonbanh_processed.csv"
)

sys.path.insert(0, str(THU_MUC_BAN_GIAO))

import du_doan


app = Flask(__name__)

with open(
    THU_MUC_BAN_GIAO / "lua_chon_dau_vao.json",
    encoding="utf-8"
) as tep:
    LUA_CHON = json.load(tep)

# Nap du lieu xe de phuc vu thong ke
DU_LIEU_XE = pd.read_csv(DUONG_DAN_DU_LIEU)

DU_LIEU_XE["gia_ban"] = pd.to_numeric(
    DU_LIEU_XE["gia_ban"],
    errors="coerce"
)

DU_LIEU_XE["tuoi_xe"] = pd.to_numeric(
    DU_LIEU_XE["tuoi_xe"],
    errors="coerce"
)

DU_LIEU_XE = DU_LIEU_XE.dropna(
    subset=["gia_ban"]
).copy()

GIOI_HAN_DAU_VAO = {
    "so_km_da_di": 1_000_000,
    "tuoi_xe": 50,
    "so_cho_ngoi": 100,
    "so_cua": 10,
    "dung_tich_dong_co": 10
}
GIOI_HAN_GIA_RAO = 100_000_000_000


def kiem_tra_gioi_han_dau_vao(thong_tin):
    ten_cot = {
        "so_km_da_di": "Số km đã đi",
        "tuoi_xe": "Tuổi xe",
        "so_cho_ngoi": "Số chỗ ngồi",
        "so_cua": "Số cửa",
        "dung_tich_dong_co": "Dung tích động cơ"
    }
    for cot, gioi_han in GIOI_HAN_DAU_VAO.items():
        gia_tri = thong_tin.get(cot)
        if gia_tri is None or gia_tri == "":
            continue
        try:
            so = float(gia_tri)
        except (TypeError, ValueError):
            raise ValueError(f"{ten_cot[cot]} phải là số hợp lệ")
        if not np.isfinite(so) or so < 0 or so > gioi_han:
            raise ValueError(f"{ten_cot[cot]} phải nằm trong khoảng 0–{gioi_han:,}")
    return True


def kiem_tra_to_hop_dac_trung(thong_tin):
    hang_xe = str(thong_tin.get("hang_xe") or "").strip()
    dong_xe = str(thong_tin.get("dong_xe") or "").strip()

    if not hang_xe:
        return True

    du_lieu_loc = DU_LIEU_XE[
        DU_LIEU_XE["hang_xe"].astype(str) == hang_xe
    ]
    if du_lieu_loc.empty:
        raise ValueError("Hãng xe không có trong dữ liệu tham chiếu")

    if dong_xe:
        du_lieu_theo_dong = du_lieu_loc[
            du_lieu_loc["dong_xe"].astype(str) == dong_xe
        ]
        if du_lieu_theo_dong.empty:
            raise ValueError("Dòng xe không phù hợp với hãng xe đã chọn")
        du_lieu_loc = du_lieu_theo_dong

    cot_so = ["so_cho_ngoi", "dung_tich_dong_co", "so_cua"]
    ten_cot = {
        "so_cho_ngoi": "Số chỗ ngồi",
        "kieu_dang": "Kiểu dáng",
        "nhien_lieu": "Nhiên liệu",
        "dung_tich_dong_co": "Dung tích động cơ",
        "hop_so": "Hộp số",
        "dan_dong": "Dẫn động",
        "so_cua": "Số cửa",
        "xuat_xu": "Xuất xứ"
    }

    for cot, ten in ten_cot.items():
        gia_tri = thong_tin.get(cot)
        if gia_tri is None or gia_tri == "" or cot not in du_lieu_loc.columns:
            continue

        if cot in cot_so:
            try:
                gia_tri_so = float(gia_tri)
            except (TypeError, ValueError):
                raise ValueError(f"{ten} không hợp lệ")
            cac_gia_tri = pd.to_numeric(
                du_lieu_loc[cot],
                errors="coerce"
            ).dropna().to_numpy()
            hop_le = bool(np.isclose(cac_gia_tri, gia_tri_so, atol=1e-6).any())
        else:
            cac_gia_tri = set(
                du_lieu_loc[cot].dropna().astype(str).str.strip().tolist()
            )
            hop_le = str(gia_tri).strip() in cac_gia_tri

        if not hop_le:
            raise ValueError(f"{ten} không phù hợp với hãng hoặc dòng xe đã chọn")

    return True


# Nap mo hinh mot lan khi khoi dong website
du_doan.tai_mo_hinh()


# --------------------------------------------------
# CAC TRANG GIAO DIEN
# --------------------------------------------------

@app.route("/")
def trang_chu():
    return render_template("index.html", trang="du-doan")


@app.route("/kiem-tra-gia")
def trang_kiem_tra():
    return render_template("index.html", trang="kiem-tra")


@app.route("/thong-ke")
def trang_thong_ke():
    return render_template("index.html", trang="thong-ke")


# --------------------------------------------------
# CAC API DAU VAO
# --------------------------------------------------

@app.route("/api/options", methods=["GET"])
def lay_lua_chon():
    return jsonify({
        "cot_so": LUA_CHON["cot_so"],
        "cot_chu": LUA_CHON["cot_chu"],
        "co_the_de_trong": LUA_CHON["co_the_de_trong"],
        "dong_xe_theo_hang": LUA_CHON["dong_xe_theo_hang"],
        "dac_trung_dau_vao": du_doan.CAC_COT
    })


# Tra ve cac lua chon ky thuat theo hang va dong xe dang chon
@app.route("/api/options/dependent", methods=["GET"])
def lay_lua_chon_phu_thuoc():
    cot_lien_ket = [
        "dong_xe", "so_cho_ngoi", "kieu_dang", "nhien_lieu",
        "dung_tich_dong_co", "hop_so", "dan_dong", "so_cua", "xuat_xu"
    ]
    du_lieu_loc = DU_LIEU_XE
    hang_xe = request.args.get("hang_xe", "").strip()
    dong_xe = request.args.get("dong_xe", "").strip()

    if hang_xe and "hang_xe" in du_lieu_loc.columns:
        du_lieu_loc = du_lieu_loc[
            du_lieu_loc["hang_xe"].astype(str) == hang_xe
        ]

    if dong_xe and "dong_xe" in du_lieu_loc.columns:
        du_lieu_theo_dong = du_lieu_loc[
            du_lieu_loc["dong_xe"].astype(str) == dong_xe
        ]
        if not du_lieu_theo_dong.empty:
            du_lieu_loc = du_lieu_theo_dong

    ket_qua = {}
    for cot in cot_lien_ket:
        if cot not in du_lieu_loc.columns:
            ket_qua[cot] = []
            continue

        gia_tri = du_lieu_loc[cot].dropna()
        if cot in ["so_cho_ngoi", "dung_tich_dong_co", "so_cua"]:
            gia_tri = pd.to_numeric(gia_tri, errors="coerce").dropna()
            ket_qua[cot] = sorted(
                {float(x) for x in gia_tri.tolist()}
            )
        else:
            ket_qua[cot] = sorted(
                {
                    str(x).strip()
                    for x in gia_tri.tolist()
                    if str(x).strip() and str(x).strip() != "-"
                },
                key=str.casefold
            )

    return jsonify(ket_qua)


# --------------------------------------------------
# API DU DOAN GIA
# --------------------------------------------------

@app.route("/api/predict", methods=["POST"])
def du_doan_gia_xe():
    du_lieu = request.get_json(silent=True) or {}
    thong_tin = du_lieu.get("thong_tin", du_lieu)

    if not isinstance(thong_tin, dict):
        return jsonify({
            "loi": "Thông tin xe không hợp lệ"
        }), 400

    try:
        kiem_tra_gioi_han_dau_vao(thong_tin)
        kiem_tra_to_hop_dac_trung(thong_tin)
        ket_qua = du_doan.du_doan_gia(thong_tin)

        return jsonify({
            "gia_du_doan": ket_qua["gia_du_doan"],
            "khoang_tham_khao": ket_qua["khoang_tham_khao"],
            "canh_bao": ket_qua["canh_bao"]
        })

    except ValueError as e:
        return jsonify({"loi": str(e)}), 400

    except Exception:
        app.logger.exception("Loi khi du doan gia xe")
        return jsonify({
            "loi": "Không thể thực hiện dự đoán"
        }), 500


# --------------------------------------------------
# API KIEM TRA GIA RAO
# --------------------------------------------------

@app.route("/api/check-price", methods=["POST"])
def kiem_tra_gia_rao():
    du_lieu = request.get_json(silent=True) or {}

    thong_tin = du_lieu.get("thong_tin", {})
    gia_rao = du_lieu.get("gia_rao")

    try:
        if not isinstance(thong_tin, dict):
            raise ValueError("Thông tin xe không hợp lệ")

        gia_rao = float(gia_rao)

        if not np.isfinite(gia_rao) or gia_rao <= 0:
            raise ValueError("Giá rao bán phải lớn hơn 0")
        if gia_rao > GIOI_HAN_GIA_RAO:
            raise ValueError("Giá rao bán không được vượt quá 100 tỷ đồng")

        kiem_tra_gioi_han_dau_vao(thong_tin)
        kiem_tra_to_hop_dac_trung(thong_tin)
        ket_qua = du_doan.du_doan_gia(thong_tin)

        gia_du_doan = ket_qua["gia_du_doan"]
        gia_thap, gia_cao = ket_qua["khoang_tham_khao"]

        if gia_rao < gia_du_doan:
            danh_gia = "Thấp hơn giá mô hình dự đoán"
        elif gia_rao > gia_du_doan:
            danh_gia = "Cao hơn giá mô hình dự đoán"
        else:
            danh_gia = "Bằng giá mô hình dự đoán"

        return jsonify({
            "gia_rao": gia_rao,
            "gia_du_doan": gia_du_doan,
            "khoang_tham_khao": [gia_thap, gia_cao],
            "chenh_lech": gia_rao - gia_du_doan,
            "ty_le_chenh_lech": (
                (gia_rao - gia_du_doan) / gia_du_doan * 100
                if gia_du_doan else None
            ),
            "danh_gia": danh_gia,
            "canh_bao": ket_qua["canh_bao"]
        })

    except (ValueError, TypeError) as e:
        return jsonify({"loi": str(e)}), 400

    except Exception:
        app.logger.exception("Loi khi kiem tra gia rao")
        return jsonify({
            "loi": "Không thể kiểm tra giá rao bán"
        }), 500


# --------------------------------------------------
# CAC HAM HO TRO THONG KE
# --------------------------------------------------

def tinh_chi_so(du_lieu):
    gia = pd.to_numeric(
        du_lieu["gia_ban"],
        errors="coerce"
    ).dropna()

    if gia.empty:
        return None

    return {
        "so_xe": int(gia.count()),
        "gia_thap_nhat": float(gia.min()),
        "gia_cao_nhat": float(gia.max()),
        "gia_trung_binh": float(gia.mean()),
        "gia_trung_vi": float(gia.median()),
        "gia_p25": float(gia.quantile(0.25)),
        "gia_p75": float(gia.quantile(0.75))
    }


def tao_bieu_do_phan_bo(du_lieu):
    gia = pd.to_numeric(
        du_lieu["gia_ban"],
        errors="coerce"
    ).dropna()

    if gia.empty:
        return []

    moc_duoi = float(gia.quantile(0.05))
    moc_tren = float(gia.quantile(0.95))

    if moc_tren <= moc_duoi:
        return [{
            "tu": moc_duoi,
            "den": moc_tren,
            "so_xe": int(gia.count()),
            "loai": "toan_bo"
        }]

    ket_qua = [{
        "tu": 0.0,
        "den": moc_duoi,
        "so_xe": int((gia < moc_duoi).sum()),
        "loai": "duoi"
    }]

    edges = np.linspace(moc_duoi, moc_tren, 9)
    for i in range(len(edges) - 1):
        dau = float(edges[i])
        cuoi = float(edges[i + 1])
        if i == len(edges) - 2:
            so_xe = int(((gia >= dau) & (gia <= cuoi)).sum())
        else:
            so_xe = int(((gia >= dau) & (gia < cuoi)).sum())

        ket_qua.append({
            "tu": dau,
            "den": cuoi,
            "so_xe": so_xe,
            "loai": "khoang"
        })

    ket_qua.append({
        "tu": moc_tren,
        "den": None,
        "so_xe": int((gia > moc_tren).sum()),
        "loai": "tren"
    })
    return ket_qua

def tao_bang_theo_nhom(du_lieu, cot_nhom):
    ket_qua = []

    nhom = du_lieu.groupby(
        cot_nhom,
        dropna=True
    )

    for gia_tri, du_lieu_nhom in nhom:
        chi_so = tinh_chi_so(du_lieu_nhom)

        if chi_so is None:
            continue

        ket_qua.append({
            "gia_tri": (
                int(gia_tri)
                if cot_nhom == "tuoi_xe"
                else str(gia_tri)
            ),
            **chi_so
        })

    return ket_qua


# --------------------------------------------------
# API LUA CHON THONG KE
# --------------------------------------------------

@app.route("/api/statistics/options", methods=["GET"])
def lua_chon_thong_ke():
    cot_loc = ["hang_xe", "khu_vuc", "kieu_dang", "hop_so", "xuat_xu"]
    lua_chon = {}

    for cot in cot_loc:
        if cot in DU_LIEU_XE.columns:
            lua_chon[cot] = sorted(
                DU_LIEU_XE[cot].dropna().astype(str).unique().tolist()
            )
        else:
            lua_chon[cot] = []

    lua_chon["tuoi_xe"] = sorted(
        DU_LIEU_XE["tuoi_xe"].dropna().astype(int).unique().tolist()
    )

    return jsonify(lua_chon)


# --------------------------------------------------
# API THONG KE DASHBOARD
# --------------------------------------------------

@app.route("/api/statistics", methods=["GET"])
def thong_ke_thi_truong():
    cot_loc = [
        "hang_xe", "tuoi_xe", "khu_vuc",
        "kieu_dang", "hop_so", "xuat_xu"
    ]
    du_lieu_loc = DU_LIEU_XE.copy()
    dieu_kien = []

    for cot in cot_loc:
        cac_gia_tri = request.args.getlist(cot)
        if not cac_gia_tri:
            continue

        if cot == "tuoi_xe":
            try:
                cac_gia_tri = [int(x) for x in cac_gia_tri]
            except ValueError:
                return jsonify({"loi": "Giá trị tuổi xe không hợp lệ"}), 400
            du_lieu_loc = du_lieu_loc[du_lieu_loc[cot].isin(cac_gia_tri)]
        else:
            du_lieu_loc = du_lieu_loc[
                du_lieu_loc[cot].astype(str).isin(cac_gia_tri)
            ]

        dieu_kien.append({
            "hang_xe": "hãng xe",
            "tuoi_xe": "tuổi xe",
            "khu_vuc": "khu vực",
            "kieu_dang": "kiểu dáng",
            "hop_so": "hộp số",
            "xuat_xu": "xuất xứ"
        }[cot])

    tong_quan = tinh_chi_so(du_lieu_loc)
    phan_bo = tao_bieu_do_phan_bo(du_lieu_loc)

    bang_hang = tao_bang_theo_nhom(du_lieu_loc, "hang_xe")
    bang_hang.sort(key=lambda x: x["so_xe"], reverse=True)

    bang_tuoi = tao_bang_theo_nhom(du_lieu_loc, "tuoi_xe")
    bang_tuoi.sort(key=lambda x: x["gia_tri"])

    bang_kieu_dang = tao_bang_theo_nhom(du_lieu_loc, "kieu_dang")
    bang_kieu_dang.sort(
        key=lambda x: x["gia_trung_vi"],
        reverse=True
    )

    du_lieu_tuoi = du_lieu_loc.copy()
    du_lieu_tuoi["nhom_tuoi"] = pd.cut(
        pd.to_numeric(du_lieu_tuoi["tuoi_xe"], errors="coerce"),
        bins=[-1, 3, 7, 12, np.inf],
        labels=["0–3 năm", "4–7 năm", "8–12 năm", "Trên 12 năm"]
    )
    bang_tuoi_nhom = tao_bang_theo_nhom(du_lieu_tuoi, "nhom_tuoi")
    thu_tu_tuoi = {
        "0–3 năm": 0,
        "4–7 năm": 1,
        "8–12 năm": 2,
        "Trên 12 năm": 3
    }
    bang_tuoi_nhom.sort(
        key=lambda x: thu_tu_tuoi.get(x["gia_tri"], 99)
    )

    nguong_mau = 30
    insights = []
    tong_so = int(len(du_lieu_loc))

    if tong_so == 0:
        return jsonify({
            "tong_quan": None,
            "phan_bo_gia": [],
            "bang_theo_hang": [],
            "bang_theo_tuoi": [],
            "bang_theo_kieu_dang": [],
            "bang_theo_tuoi_nhom": [],
            "insights": [],
            "nguong_mau": nguong_mau,
            "mo_ta_pham_vi": "Không có tin đăng phù hợp với điều kiện lọc."
        })

    ti_le = tong_so / len(DU_LIEU_XE) * 100 if len(DU_LIEU_XE) else 0
    insights.append(
        f"Phạm vi đang chọn có {tong_so:,} tin đăng, "
        f"chiếm {ti_le:.1f}% tổng số tin trong bộ dữ liệu."
    )

    if tong_quan:
        q1 = tong_quan["gia_p25"]
        q3 = tong_quan["gia_p75"]
        do_rong = q3 - q1
        insights.append(
            f"50% tin đăng nằm trong khoảng {q1 / 1e9:.2f}–{q3 / 1e9:.2f} tỷ đồng "
            f"(độ rộng {do_rong / 1e9:.2f} tỷ đồng). "
            "Đây là khoảng chứa 50% tin đăng ở giữa phân bố và ít bị chi phối bởi các mức giá cực đoan."
        )

    if phan_bo:
        khoang_pho_bien = max(phan_bo, key=lambda x: x["so_xe"])
        if khoang_pho_bien["loai"] == "duoi":
            mo_ta = f"Dưới {khoang_pho_bien['den'] / 1e9:.2f} tỷ đồng"
        elif khoang_pho_bien["loai"] == "tren":
            mo_ta = f"Trên {khoang_pho_bien['tu'] / 1e9:.2f} tỷ đồng"
        else:
            mo_ta = (
                f"{khoang_pho_bien['tu'] / 1e9:.2f}–"
                f"{khoang_pho_bien['den'] / 1e9:.2f} tỷ đồng"
            )
        ty_le_khoang = khoang_pho_bien["so_xe"] / tong_so * 100
        insights.append(
            f"Khoảng giá có nhiều tin nhất là {mo_ta}, "
            f"gồm {khoang_pho_bien['so_xe']:,} tin ({ty_le_khoang:.1f}% phạm vi đang lọc)."
        )

    hang_du_dieu_kien = [
        x for x in bang_hang if x["so_xe"] >= nguong_mau
    ]
    if len(hang_du_dieu_kien) >= 2:
        hang_cao = max(hang_du_dieu_kien, key=lambda x: x["gia_trung_vi"])
        hang_thap = min(hang_du_dieu_kien, key=lambda x: x["gia_trung_vi"])
        if hang_thap["gia_trung_vi"] > 0:
            chenhlech = (
                hang_cao["gia_trung_vi"] / hang_thap["gia_trung_vi"] - 1
            ) * 100
            insights.append(
                f"Trong các hãng có ít nhất {nguong_mau} tin, "
                f"{hang_cao['gia_tri']} có giá trung vị cao nhất "
                f"({hang_cao['gia_trung_vi'] / 1e9:.2f} tỷ; {hang_cao['so_xe']:,} tin), còn "
                f"{hang_thap['gia_tri']} thấp nhất "
                f"({hang_thap['gia_trung_vi'] / 1e9:.2f} tỷ; {hang_thap['so_xe']:,} tin). "
                f"Mức chênh giữa hai nhóm là {chenhlech:.1f}%. "
                "Đây là so sánh giá rao bán, không phải kết luận về chất lượng xe."
            )

    kieu_du_dieu_kien = [
        x for x in bang_kieu_dang if x["so_xe"] >= nguong_mau
    ]
    if len(kieu_du_dieu_kien) >= 2:
        kieu_cao = max(kieu_du_dieu_kien, key=lambda x: x["gia_trung_vi"])
        kieu_thap = min(kieu_du_dieu_kien, key=lambda x: x["gia_trung_vi"])
        chenhlech_kieu = (
            kieu_cao["gia_trung_vi"] / kieu_thap["gia_trung_vi"] - 1
        ) * 100 if kieu_thap["gia_trung_vi"] > 0 else 0
        insights.append(
            f"Theo kiểu dáng, nhóm {kieu_cao['gia_tri']} có giá trung vị "
            f"{kieu_cao['gia_trung_vi'] / 1e9:.2f} tỷ đồng "
            f"({kieu_cao['so_xe']:,} tin), trong khi "
            f"{kieu_thap['gia_tri']} là {kieu_thap['gia_trung_vi'] / 1e9:.2f} tỷ đồng "
            f"({kieu_thap['so_xe']:,} tin). Chênh lệch giữa hai nhóm là {chenhlech_kieu:.1f}%."
        )

    tuoi_du_dieu_kien = [
        x for x in bang_tuoi_nhom if x["so_xe"] >= nguong_mau
    ]
    if len(tuoi_du_dieu_kien) >= 2:
        tuoi_cao = max(tuoi_du_dieu_kien, key=lambda x: x["gia_trung_vi"])
        tuoi_thap = min(tuoi_du_dieu_kien, key=lambda x: x["gia_trung_vi"])
        chenhlech_tuoi = (
            tuoi_cao["gia_trung_vi"] / tuoi_thap["gia_trung_vi"] - 1
        ) * 100 if tuoi_thap["gia_trung_vi"] > 0 else 0
        insights.append(
            f"So sánh theo nhóm tuổi xe: {tuoi_cao['gia_tri']} có giá trung vị "
            f"{tuoi_cao['gia_trung_vi'] / 1e9:.2f} tỷ đồng "
            f"({tuoi_cao['so_xe']:,} tin); {tuoi_thap['gia_tri']} là "
            f"{tuoi_thap['gia_trung_vi'] / 1e9:.2f} tỷ đồng "
            f"({tuoi_thap['so_xe']:,} tin), chênh lệch {chenhlech_tuoi:.1f}%. "
            "Đây là mối liên hệ trong dữ liệu, không khẳng định quan hệ nhân quả."
        )

    return jsonify({
        "tong_quan": tong_quan,
        "phan_bo_gia": phan_bo,
        "bang_theo_hang": bang_hang,
        "bang_theo_tuoi": bang_tuoi,
        "bang_theo_kieu_dang": bang_kieu_dang,
        "bang_theo_tuoi_nhom": bang_tuoi_nhom,
        "insights": insights,
        "nguong_mau": nguong_mau,
        "mo_ta_pham_vi": (
            "Toàn bộ thị trường tin đăng"
            if not dieu_kien
            else "Đang lọc theo: " + ", ".join(dieu_kien)
        )
    })

if __name__ == "__main__":
    app.run(debug=True)
