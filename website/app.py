
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from flask import Flask, jsonify, render_template, request


THU_MUC_DU_AN = Path(__file__).resolve().parent.parent
THU_MUC_BAN_GIAO = THU_MUC_DU_AN / "ban_giao_chuong6"
DUONG_DAN_DU_LIEU = (
    THU_MUC_DU_AN / "data" / "processed" / "bonbanhcleaned.csv"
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

# Chuan hoa cot nam san xuat do du lieu xu ly co the dung ten cot chi tiet
if "nam_san_xuat" not in DU_LIEU_XE.columns:
    if "nam_san_xuat_ct" in DU_LIEU_XE.columns:
        DU_LIEU_XE["nam_san_xuat"] = DU_LIEU_XE["nam_san_xuat_ct"]
    else:
        DU_LIEU_XE["nam_san_xuat"] = np.nan

DU_LIEU_XE["nam_san_xuat"] = pd.to_numeric(
    DU_LIEU_XE["nam_san_xuat"],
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
        du_lieu_loc = du_lieu_loc[
            du_lieu_loc["dong_xe"].astype(str).str.strip().str.casefold()
            == dong_xe.casefold()
        ]

    ket_qua = {}
    for cot in cot_lien_ket:
        if cot not in du_lieu_loc.columns:
            ket_qua[cot] = []
            continue

        gia_tri = du_lieu_loc[cot].dropna()
        if cot not in ["so_cho_ngoi", "dung_tich_dong_co", "so_cua"]:
            gia_tri = gia_tri[
                gia_tri.astype(str).str.strip().ne("")
                & gia_tri.astype(str).str.strip().ne("-")
            ]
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
                if cot_nhom in ["tuoi_xe", "nam_san_xuat"]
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
    cot_loc = ["hang_xe", "dong_xe", "nam_san_xuat", "khu_vuc"]
    gia_tri_khong_hop_le = {
        "", "-", "chưa xác định", "không xác định",
        "không rõ", "nan", "none", "null"
    }
    lua_chon = {}

    # Moi danh sach lua chon duoc tinh theo cac bo loc khac dang ap dung
    for cot in cot_loc:
        du_lieu_loc = DU_LIEU_XE.copy()

        for cot_khac in cot_loc:
            if cot_khac == cot:
                continue
            cac_gia_tri = request.args.getlist(cot_khac)
            if not cac_gia_tri:
                continue
            if cot_khac == "nam_san_xuat":
                cac_nam = pd.to_numeric(
                    du_lieu_loc[cot_khac], errors="coerce"
                )
                du_lieu_loc = du_lieu_loc[cac_nam.isin(
                    [int(x) for x in cac_gia_tri]
                )]
            else:
                du_lieu_loc = du_lieu_loc[
                    du_lieu_loc[cot_khac].astype(str).isin(cac_gia_tri)
                ]

        if cot not in du_lieu_loc.columns:
            lua_chon[cot] = []
            continue

        gia_tri = du_lieu_loc[cot].dropna()
        if cot == "nam_san_xuat":
            lua_chon[cot] = sorted(
                pd.to_numeric(gia_tri, errors="coerce")
                .dropna().astype(int).unique().tolist()
            )
        else:
            cac_muc = gia_tri.astype(str).str.strip()
            cac_muc = cac_muc[
                ~cac_muc.str.casefold().isin(gia_tri_khong_hop_le)
            ]
            lua_chon[cot] = sorted(cac_muc.unique().tolist())

    return jsonify(lua_chon)


# --------------------------------------------------
# API THONG KE DASHBOARD
# --------------------------------------------------

@app.route("/api/statistics", methods=["GET"])
def thong_ke_thi_truong():
    cot_loc = ["hang_xe", "dong_xe", "nam_san_xuat", "khu_vuc"]
    du_lieu_loc = DU_LIEU_XE.copy()
    dieu_kien = []

    for cot in cot_loc:
        cac_gia_tri = request.args.getlist(cot)
        if not cac_gia_tri:
            continue

        if cot == "nam_san_xuat":
            try:
                cac_gia_tri = [int(x) for x in cac_gia_tri]
            except ValueError:
                return jsonify({"loi": "Giá trị năm sản xuất không hợp lệ"}), 400
            du_lieu_loc = du_lieu_loc[du_lieu_loc[cot].isin(cac_gia_tri)]
        else:
            du_lieu_loc = du_lieu_loc[
                du_lieu_loc[cot].astype(str).isin(cac_gia_tri)
            ]

        dieu_kien.append({
            "hang_xe": "hãng xe",
            "dong_xe": "dòng xe",
            "nam_san_xuat": "năm sản xuất",
            "khu_vuc": "khu vực"
        }[cot])

    tong_quan = tinh_chi_so(du_lieu_loc)
    phan_bo = tao_bieu_do_phan_bo(du_lieu_loc)

    bang_hang = tao_bang_theo_nhom(du_lieu_loc, "hang_xe")
    bang_hang.sort(key=lambda x: x["so_xe"], reverse=True)

    bang_nam = tao_bang_theo_nhom(du_lieu_loc, "nam_san_xuat")
    bang_nam.sort(key=lambda x: x["gia_tri"])

    bang_kieu_dang = tao_bang_theo_nhom(du_lieu_loc, "kieu_dang")
    bang_kieu_dang.sort(key=lambda x: x["so_xe"], reverse=True)

    nguong_mau = 30
    tong_so = int(len(du_lieu_loc))
    insights = []

    if tong_so == 0:
        return jsonify({
            "tong_quan": None, "phan_bo_gia": [], "bang_theo_hang": [],
            "bang_theo_nam": [], "bang_theo_kieu_dang": [],
            "insights": [],
            "nguong_mau": nguong_mau,
            "mo_ta_pham_vi": "Không có tin đăng phù hợp với điều kiện lọc."
        })

    if tong_so < nguong_mau:
        insights.append({
            "title": "Phạm vi lọc hiện có ít tin đăng",
            "details": [
                f"Có {tong_so:,} tin đăng phù hợp; cần ít nhất {nguong_mau} tin để đưa ra nhận định so sánh.",
                "Các chỉ số vẫn được cập nhật theo bộ lọc, nhưng chưa nên xem đây là xu hướng chung."
            ]
        })
    else:
        # Insight 1: phan bo gia, cung mot cach tinh voi bieu do histogram
        if phan_bo:
            khoang = max(phan_bo, key=lambda x: x["so_xe"])
            if khoang["loai"] == "duoi":
                ten_khoang = f"dưới {khoang['den']/1e9:.2f} tỷ đồng"
            elif khoang["loai"] == "tren":
                ten_khoang = f"trên {khoang['tu']/1e9:.2f} tỷ đồng"
            else:
                ten_khoang = f"từ {khoang['tu']/1e9:.2f} đến {khoang['den']/1e9:.2f} tỷ đồng"

            insights.append({
                "title": "Khoảng giá có nhiều tin đăng nhất",
                "details": [
                    f"Khoảng {ten_khoang} có {khoang['so_xe']:,} tin đăng.",
                    f"Chiếm {khoang['so_xe']/tong_so*100:.1f}% tổng số tin trong phạm vi đang chọn."
                ]
            })

        cac_chieu_loc = {
            cot for cot in cot_loc if request.args.getlist(cot)
        }

        # Insight 2: so sanh gia trung binh dung cung tap 10 hang tren bieu do
        if "hang_xe" not in cac_chieu_loc:
            nhom_hang = [
                x for x in bang_hang
                if x["so_xe"] >= nguong_mau and x["gia_trung_binh"] > 0
            ]
            top_hang = sorted(
                nhom_hang,
                key=lambda x: x["so_xe"],
                reverse=True
            )[:10]

            if len(top_hang) >= 2:
                cao = max(top_hang, key=lambda x: x["gia_trung_binh"])
                thap = min(top_hang, key=lambda x: x["gia_trung_binh"])
                chenhlech = (
                    (cao["gia_trung_binh"] / thap["gia_trung_binh"] - 1) * 100
                    if thap["gia_trung_binh"] > 0 else 0
                )
                insights.append({
                    "title": "Giá rao bán trung bình giữa các hãng phổ biến",
                    "details": [
                        f"Trong nhóm tối đa 10 hãng có nhiều tin đăng, {cao['gia_tri']} có giá trung bình cao nhất ({cao['gia_trung_binh']/1e9:.2f} tỷ đồng).",
                        f"Mức này cao hơn {thap['gia_tri']} khoảng {chenhlech:.1f}%."
                    ]
                })

        # Insight 3: so sanh gia trung binh theo nam san xuat nhu bieu do duong
        if "nam_san_xuat" not in cac_chieu_loc:
            nhom_nam = [
                x for x in bang_nam
                if x["so_xe"] >= nguong_mau and x["gia_trung_binh"] > 0
            ]
            if len(nhom_nam) >= 2:
                cao = max(nhom_nam, key=lambda x: x["gia_trung_binh"])
                thap = min(nhom_nam, key=lambda x: x["gia_trung_binh"])
                chenhlech = (
                    (cao["gia_trung_binh"] / thap["gia_trung_binh"] - 1) * 100
                    if thap["gia_trung_binh"] > 0 else 0
                )
                insights.append({
                    "title": "Giá rao bán trung bình theo năm sản xuất",
                    "details": [
                        f"Năm {cao['gia_tri']} có giá trung bình cao nhất ({cao['gia_trung_binh']/1e9:.2f} tỷ đồng) trong các năm đủ 30 tin đăng.",
                        f"Mức này cao hơn năm {thap['gia_tri']} khoảng {chenhlech:.1f}%."
                    ]
                })

        # Insight 4: so luong tin dang theo kieu dang nhu bieu do cot
        nhom_kieu_dang = [
            x for x in bang_kieu_dang if x["so_xe"] > 0
        ]
        if nhom_kieu_dang:
            nhom_kieu_dang.sort(
                key=lambda x: x["so_xe"],
                reverse=True
            )
            pho_bien = nhom_kieu_dang[0]
            insights.append({
                "title": "Kiểu dáng có nhiều tin đăng nhất",
                "details": [
                    f"{pho_bien['gia_tri']} có {pho_bien['so_xe']:,} tin đăng.",
                    f"Chiếm {pho_bien['so_xe']/tong_so*100:.1f}% tổng số tin trong phạm vi đang chọn."
                ]
            })

        if not insights:
            insights.append({
                "title": "Chưa đủ dữ liệu để rút ra điểm nổi bật",
                "details": [
                    f"Phạm vi hiện có {tong_so:,} tin đăng.",
                    "Các biểu đồ vẫn thể hiện số liệu theo bộ lọc hiện tại."
                ]
            })

    return jsonify({
        "tong_quan": tong_quan,
        "phan_bo_gia": phan_bo,
        "bang_theo_hang": bang_hang,
        "bang_theo_nam": bang_nam,
        "bang_theo_kieu_dang": bang_kieu_dang,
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
