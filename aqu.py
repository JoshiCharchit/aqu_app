import requests
import json
import streamlit as st
from datetime import datetime

# ======================
# CONFIG
# ======================
API_KEY = "b7900118-841a-48a1-a430-2faa96e05a0d"
BASE_URL = "https://view.roambee.com/services"

HEADERS = {
    "apikey": API_KEY,
    "Content-Type": "application/json"
}

# ======================
# FUNCTIONS
# ======================
def fetch_shipments():
    url = f"{BASE_URL}/v2/shipment?$size=30&$offset=0&$fields=bee_name,bee_imei,data,account_id,active&$filter=parent_shipment%20exists%20false%20and%20account_name%20has%20%27empresas_aquachile_sa%27%20and%20active%20eq%20%270%27&$orderBy=actual_arrival_timestamp%20desc,scheduled_arrival_timestamp%20desc"
    resp = requests.get(url, headers=HEADERS, timeout=60)
    if resp.status_code == 200:
        return resp.json().get("data", [])
    else:
        st.error(f"Shipment request failed: {resp.status_code}")
        return []


def extract_imeis(shipments):
    imeis = []
    for shipment in shipments:
        try:
            shipment_data = json.loads(shipment.get("data", "{}"))
            ble_list = shipment_data.get("BLE", [])
            for ble in ble_list:
                imeis.append(ble.get("imei"))
        except Exception:
            pass
    return list(set([i for i in imeis if i]))


def fetch_payloads(imei, from_date, to_date):
    url = f"{BASE_URL}/bee/bee_messages?bid={imei}&fromDate={from_date}&toDate={to_date}"
    resp = requests.get(url, headers=HEADERS, timeout=60)
    if resp.status_code == 200:
        try:
            payloads = resp.json()
            if isinstance(payloads, list) and payloads:
                rbmdl_payloads = [
                    p for p in payloads
                    if "msg" in p and "RBMDL" in p["msg"].get("payload", "")
                ]

                if not rbmdl_payloads:
                    return None, None, None, None, None

                rbmdl_sorted = sorted(
                    rbmdl_payloads,
                    key=lambda x: x.get("msg", {}).get("created_date", 0)
                )

                oldest_time = rbmdl_sorted[0]["msg"].get("created_date", 0)
                latest_time = rbmdl_sorted[-1]["msg"].get("created_date", 0)

                # Check gaps > 11 minutes
                gaps = []
                for i in range(1, len(rbmdl_sorted)):
                    t1 = datetime.fromtimestamp(rbmdl_sorted[i-1]["msg"]["created_date"] / 1000)
                    t2 = datetime.fromtimestamp(rbmdl_sorted[i]["msg"]["created_date"] / 1000)
                    diff = (t2 - t1).total_seconds() / 60
                    if diff > 11:
                        gaps.append((t1, t2, round(diff, 2)))

                return rbmdl_sorted, oldest_time, latest_time, len(rbmdl_sorted), gaps
            else:
                return None, None, None, None, None
        except Exception as e:
            st.error(f"Error parsing payloads for {imei}: {e}")
            return None, None, None, None, None
    else:
        st.error(f"Payload request failed ({resp.status_code}) for {imei}")
        return None, None, None, None, None


# ======================
# CUSTOM CSS
# ======================
st.markdown("""
<style>
    .big-title {
        font-size:38px !important;
        font-weight: bold;
        color: #2C3E50;
        text-align: center;
        margin-bottom: 15px;
    }
    .sub-header {
        font-size:22px !important;
        font-weight: 600;
        color: #1ABC9C;
        margin-top: 25px;
        margin-bottom: 10px;
    }
    .card {
        background: #F8F9F9;
        padding: 18px 20px;
        border-radius: 14px;
        box-shadow: 0px 4px 8px rgba(0,0,0,0.08);
        margin: 8px 0px;
    }
    .success-msg {
        color: #27AE60;
        font-weight: 600;
    }
    .error-msg {
        color: #E74C3C;
        font-weight: 600;
    }
    .warning-msg {
        color: #E67E22;
        font-weight: 600;
    }
    .gap-card {
        background: #FDEDEC;
        border-left: 6px solid #E74C3C;
        padding: 12px;
        margin: 5px 0;
        border-radius: 8px;
    }
    .ok-card {
        background: #EAFEF1;
        border-left: 6px solid #27AE60;
        padding: 12px;
        margin: 5px 0;
        border-radius: 8px;
    }
</style>
""", unsafe_allow_html=True)


# ======================
# STREAMLIT UI
# ======================
st.markdown("<div class='big-title'>📦 Aquachile RBMDL Payload Gap Report</div>", unsafe_allow_html=True)

mode = st.radio("Choose Mode:", ["📌 Manual IMEI Selection", "📑 Run Full Report"])

if mode == "📌 Manual IMEI Selection":
    shipments = fetch_shipments()
    imeis = extract_imeis(shipments)

    if imeis:
        selected_imei = st.selectbox("Select IMEI", imeis)
        col1, col2 = st.columns(2)
        with col1:
            from_date = st.date_input("From Date", datetime.today())
        with col2:
            to_date = st.date_input("To Date", datetime.today())

        if st.button("🔍 Check Gaps for Selected IMEI"):
            payloads, oldest_time, latest_time, count, gaps = fetch_payloads(
                selected_imei,
                from_date.strftime("%Y-%m-%d"),
                to_date.strftime("%Y-%m-%d")
            )

            if payloads:
                oldest_dt = datetime.fromtimestamp(oldest_time / 1000)
                latest_dt = datetime.fromtimestamp(latest_time / 1000)

                st.markdown("<div class='sub-header'>📊 Result</div>", unsafe_allow_html=True)
                st.markdown(f"<div class='card'><b>IMEI:</b> {selected_imei} <br><b>Payloads:</b> {count} <br><b>Oldest:</b> {oldest_dt} <br><b>Latest:</b> {latest_dt}</div>", unsafe_allow_html=True)

                if gaps:
                    st.markdown("<div class='error-msg'>⚠️ Data Gaps Found:</div>", unsafe_allow_html=True)
                    for g in gaps:
                        st.markdown(f"<div class='gap-card'>🛑 Gap from <b>{g[0]}</b> → <b>{g[1]}</b> ⏱ {g[2]} min</div>", unsafe_allow_html=True)
                else:
                    st.markdown("<div class='ok-card'>✅ No Data Gaps Found</div>", unsafe_allow_html=True)
            else:
                st.warning("No RBMDL payloads found for this IMEI.")

    else:
        st.warning("No IMEIs found in shipments.")

elif mode == "📑 Run Full Report":
    if st.button("🔄 Generate Report for All IMEIs"):
        shipments = fetch_shipments()
        imeis = extract_imeis(shipments)

        if not imeis:
            st.warning("No IMEIs found.")
        else:
            from_date = st.date_input("From Date", datetime.today())
            to_date = st.date_input("To Date", datetime.today())

            report = []
            for imei in imeis:
                payloads, oldest_time, latest_time, count, gaps = fetch_payloads(
                    imei,
                    from_date.strftime("%Y-%m-%d"),
                    to_date.strftime("%Y-%m-%d")
                )

                if payloads:
                    oldest_dt = datetime.fromtimestamp(oldest_time / 1000)
                    latest_dt = datetime.fromtimestamp(latest_time / 1000)
                    if gaps:
                        status = f"⚠️ {len(gaps)} Gap(s) Found"
                    else:
                        status = "✅ No Gaps"
                    report.append({
                        "IMEI": imei,
                        "Payloads": count,
                        "Oldest": oldest_dt,
                        "Latest": latest_dt,
                        "Status": status
                    })
                else:
                    report.append({
                        "IMEI": imei,
                        "Payloads": 0,
                        "Oldest": "N/A",
                        "Latest": "N/A",
                        "Status": "❌ Data Not offloaded yet"
                    })

            st.markdown("<div class='sub-header'>📊 Gap Report</div>", unsafe_allow_html=True)
            st.dataframe(report, use_container_width=True)
