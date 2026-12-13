from datetime import datetime, timezone
import pandas as pd
import plotly.express as px
import streamlit as st

from core.comparator import compare_products
from scrapers.demo import demo_products
from scrapers.lulu import collect_lulu

APP_URL = "https://pricescout-wx3xtlw5pd82ijvlixf95w.streamlit.app/"
GITHUB_URL = "https://github.com/NC25155/PriceScout"

st.set_page_config(
    page_title="PriceScout | Bahrain Grocery Prices",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
:root {
  color-scheme: light dark;
  --ps-bg:#f7f9fc; --ps-panel:#ffffff; --ps-ink:#172033;
  --ps-muted:#687386; --ps-line:#e5eaf2; --ps-soft:#eef5ff;
}
[data-theme="dark"], [data-testid="stAppViewContainer"][data-theme="dark"] {
  --ps-bg:#0e1117; --ps-panel:#171b24; --ps-ink:#f1f5fb;
  --ps-muted:#a6b0c0; --ps-line:#303846; --ps-soft:#202b3b;
}
@media (prefers-color-scheme: dark) {
  html:not([data-theme="light"]) {
    --ps-bg:#0e1117; --ps-panel:#171b24; --ps-ink:#f1f5fb;
    --ps-muted:#a6b0c0; --ps-line:#303846; --ps-soft:#202b3b;
  }
}
.block-container {max-width:1380px; padding-top:2rem; padding-bottom:3rem;}
[data-testid="stAppViewContainer"] {background:var(--ps-bg); color:var(--ps-ink);}
[data-testid="stHeader"] {background:transparent;}
[data-testid="stSidebar"] {background:var(--ps-panel); border-right:1px solid var(--ps-line);}
.ps-hero {padding:1.45rem 1.6rem; border:1px solid var(--ps-line); border-radius:20px;
background:linear-gradient(120deg,var(--ps-panel) 0%,var(--ps-soft) 100%); margin-bottom:1rem;}
.ps-kicker {font-size:.78rem; letter-spacing:.12em; text-transform:uppercase;
color:var(--ps-muted); font-weight:700;}
.ps-title {font-size:2.35rem; line-height:1.15; font-weight:800; color:var(--ps-ink); margin:.25rem 0;}
.ps-sub {color:var(--ps-muted); font-size:1rem;}
.ps-card {background:var(--ps-panel); border:1px solid var(--ps-line); border-radius:16px;
padding:1rem 1.1rem; min-height:105px;}
.ps-label {color:var(--ps-muted); font-size:.82rem; font-weight:600;}
.ps-value {color:var(--ps-ink); font-size:1.7rem; font-weight:800; margin-top:.2rem;}
.ps-note {color:var(--ps-muted); font-size:.78rem;}
div[data-testid="stMetric"] {background:var(--ps-panel); border:1px solid var(--ps-line);
padding:14px 16px; border-radius:15px;}
div[data-testid="stMetric"] label, div[data-testid="stMetric"] [data-testid="stMetricValue"],
div[data-testid="stMetric"] [data-testid="stMetricDelta"] {color:var(--ps-ink);}
.stTabs [data-baseweb="tab-list"] {gap:8px;}
.stTabs [data-baseweb="tab"] {border-radius:10px; padding:10px 16px;
background:var(--ps-panel); color:var(--ps-ink);}
.stTabs [aria-selected="true"] {border-bottom-color:#4f8cff !important;}
[data-testid="stDataFrame"], [data-testid="stTable"] {border:1px solid var(--ps-line); border-radius:12px;}
input, textarea {color:var(--ps-ink);}
a {text-decoration:none;}
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=6 * 60 * 60, show_spinner=False)
def load_live_catalog():
    """Fetch permitted public LuLu catalogue data; cache for six hours."""
    try:
        rows = collect_lulu()
        cleaned = []
        for row in rows:
            if row.get("product_name") and row.get("price") is not None:
                row["city"] = "All Bahrain"
                row["data_status"] = "Live catalogue"
                cleaned.append(row)
        return cleaned, None
    except Exception as exc:
        return [], str(exc)


def item_link_details(product):
    """Prefer a real product page; otherwise open a Google search for this exact item."""
    from urllib.parse import urlencode, urlparse

    candidates = [
        str(product.get("item_url") or "").strip(),
        str(product.get("source_url") or "").strip(),
    ]
    for url in candidates:
        if not url:
            continue
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            continue
        path = parsed.path.casefold()
        is_product_page = any(
            marker in path
            for marker in ("/p/", "/product/", "/products/", "/item/", "/dp/", "/sku/")
        )
        if is_product_page:
            return url, "Direct product page"

    product_name = str(product.get("product_name") or "").strip()
    store_name = str(product.get("store") or "").strip()
    search_terms = " ".join(part for part in (product_name, store_name, "Bahrain") if part)
    if not product_name:
        return "", "No link available"
    google_url = "https://www.google.com/search?" + urlencode({"q": search_terms})
    return google_url, "Google product search"


def product_table(rows):
    if not rows:
        st.info("No matching products in this view.")
        return
    records = []
    for p in rows:
        retailer_url, link_type = item_link_details(p)
        records.append({
            "Product": p.get("product_name", ""),
            "Store": p.get("store", ""),
            "Area": p.get("display_area") or p.get("city") or "Not specified",
            "Pack": p.get("pack_description") or "Pack not identified",
            "Price (BHD)": p.get("price"),
            "Unit price": (
                f'{p["unit_price"]:.3f} BHD/{p["unit"]}'
                if p.get("unit_price") is not None and p.get("unit")
                else "Not available"
            ),
            "Discount": (
                f'{p["discount"]:.1f}%'
                if p.get("discount") is not None and p.get("discount") > 0
                else "—"
            ),
            "Price checked": p.get("checked_at") or str(p.get("collected_at") or "")[:10],
            "Listing": p.get("data_status") or "Unverified",
            "Link type": link_type,
            "Item link": retailer_url,
        })
    frame = pd.DataFrame(records)

    st.dataframe(
        frame,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Price (BHD)": st.column_config.NumberColumn("Price (BHD)", format="%.3f"),
            "Item link": st.column_config.LinkColumn("Item link", display_text="Open item"),
        },
    )


with st.sidebar:
    st.markdown("## 🛒 PriceScout")
    st.caption("Bahrain grocery price research")
    st.divider()
    st.markdown("**Find products**")
    search = st.text_input("Search by name", placeholder="e.g. Americana, chicken strips")
    categories = [
        "All", "Rice", "Flour & Baking", "Sugar", "Cooking Oil",
        "Chicken", "Meat & Seafood", "Eggs", "Milk & Dairy", "Water",
        "Laundry", "Paper & Tissue", "Cleaning", "Personal Care",
        "Breakfast", "Canned Goods", "Pasta & Noodles", "Frozen Food",
        "Bakery", "Fruits & Vegetables", "Snacks", "Beverages",
        "Coffee & Tea", "Spices & Condiments", "Dates & Dried Fruit",
    ]
    category = st.selectbox("Category", categories)
    area = st.selectbox("Browse prices for area", [
        "All Bahrain", "Manama", "Muharraq", "Hidd", "Riffa", "Isa Town",
        "Hamad Town", "Sitra", "Hamala", "Saar", "Budaiya", "Juffair",
        "Seef", "Tubli", "A'ali", "Amwaj Islands", "Arad", "Janabiyah",
        "Sanabis", "Askar", "Zallaq", "Salmabad", "Busaiteen",
    ])
    sort_by = st.selectbox("Sort results by", ["Unit price", "Total price", "Discount"])
    st.divider()
    refresh = st.button("↻ Refresh public prices", use_container_width=True)
    st.caption("Area views include listings tagged for that area plus Bahrain-wide catalogue listings. Bahrain-wide prices are not confirmed for a specific branch.")
    st.markdown(f"[Open live website]({APP_URL})")
    st.markdown(f"[View source code]({GITHUB_URL})")

if refresh:
    load_live_catalog.clear()

with st.spinner("Checking the public catalogue…"):
    live_products, live_error = load_live_catalog()

# Only show live catalogue rows and explicitly re-verified snapshots as current prices.
# Older snapshots are not current prices and must not be presented as buy-now data.
# Current-price comparisons use only prices collected from the live retailer catalogue.
# Historical/manual snapshots are not current prices and are excluded from comparisons.
# Keep saved retailer listings available for the Offers tab,
# but exclude their unverified prices from current-price comparisons.
offer_catalogue = demo_products()
for product in live_products:
    product["data_status"] = "Live catalogue"
products = live_products
live_mode = bool(live_products)


def filter_for_area(rows, selected_area):
    """Include Bahrain-wide listings in city views without claiming branch verification."""
    if selected_area == "All Bahrain":
        return [dict(row, display_area=row.get("city") or "Not specified") for row in rows]

    visible = []
    for row in rows:
        row_city = str(row.get("city") or "All Bahrain").strip()
        if row_city == selected_area:
            visible.append(dict(row, display_area=selected_area))
        elif row_city == "All Bahrain":
            visible.append(dict(row, display_area="Bahrain-wide — not branch verified"))
    return visible


# Offer pack-size filtering based on the selected category and area.
size_scope = filter_for_area(products + offer_catalogue, area)
if category != "All":
    size_scope = [p for p in size_scope if p.get("category") == category]
size_options = sorted({
    str(p.get("pack_description")).strip()
    for p in size_scope
    if p.get("pack_description") and str(p.get("pack_description")).strip()
}, key=lambda value: value.casefold())
with st.sidebar:
    size_filter = st.selectbox("Pack size", ["All sizes"] + size_options)

st.markdown(f"""
<div class="ps-hero">
  <div class="ps-kicker">Bahrain • Grocery intelligence</div>
  <div class="ps-title">PriceScout</div>
  <div class="ps-sub">Search for a grocery item to compare prices, or browse offers and price history.</div>
</div>
""", unsafe_allow_html=True)

st.caption(
    f"{len(products)} grocery listings across the available Bahrain retailers"
    + (f" · {len(live_products)} LuLu listings refreshed from the public catalogue" if live_mode else "")
)

if area != "All Bahrain":
    exact_local_count = sum(1 for product in products if product.get("city") == area)
    bahrain_wide_count = sum(1 for product in products if product.get("city") == "All Bahrain")
    st.info(
        f"Showing {exact_local_count} listings tagged for {area} and "
        f"{bahrain_wide_count} Bahrain-wide listings. Bahrain-wide prices are not confirmed for a branch in {area}."
    )
last_checked = datetime.now().astimezone().strftime("%d %b %Y, %H:%M %Z")
st.caption(
    f"PriceScout updated: {last_checked} · Each listing includes its recorded price-check date."
)

filtered = filter_for_area(products, area)
if category != "All":
    filtered = [p for p in filtered if p.get("category") == category]
if size_filter != "All sizes":
    filtered = [p for p in filtered if str(p.get("pack_description", "")).strip() == size_filter]
if search.strip():
    q = search.casefold()
    filtered = [p for p in filtered if q in p.get("product_name", "").casefold()]

criterion = {"Unit price": "unit_price", "Total price": "total_price", "Discount": "discount"}[sort_by]
results = compare_products(filtered, criterion) if filtered else []

# Keep the comparison area hidden until the user searches for a product.
if search.strip():
    st.subheader(f"🔎 Price comparison for “{search.strip()}”")
    st.caption("Direct product pages are labelled separately from retailer catalogues or store menus.")
    col_a, col_b, col_c, col_d = st.columns(4)
    col_a.metric("Products in view", len(results))
    col_b.metric("Stores represented", len({p.get("store") for p in results}))
    discount_count = sum(1 for p in results if (p.get("discount") or 0) > 0)
    col_c.metric("Advertised discounts", discount_count)
    col_d.metric("Catalogue", "Updated")
    product_table(results)
    if results:
        st.caption("Compare like-for-like pack sizes and varieties. A lower price per kg is not necessarily the same rice variety or quality.")

# Build the category view independently of the search box so this tab always
# shows every item in the selected category (and selected area).
category_products = filter_for_area(products, area)
if category != "All":
    category_products = [p for p in category_products if p.get("category") == category]
if size_filter != "All sizes":
    category_products = [p for p in category_products if str(p.get("pack_description", "")).strip() == size_filter]
category_results = compare_products(category_products, criterion) if category_products else []

offers_tab, category_tab, history_tab, stores_tab, about_tab = st.tabs([
    "🏷️ Offers", "🛍️ All category items", "📈 Price history", "🏬 Stores", "ℹ️ About"
])

with offers_tab:
    st.subheader("Discounts")
    st.caption("Saved retailer offers are restored here, separately from live price comparisons. Saved prices are historical listings and should be checked on the retailer page before purchase.")
    offer_scope = filter_for_area(offer_catalogue + live_products, area)
    if category != "All":
        offer_scope = [p for p in offer_scope if p.get("category") == category]
    if size_filter != "All sizes":
        offer_scope = [p for p in offer_scope if str(p.get("pack_description", "")).strip() == size_filter]
    offer_candidates = compare_products(offer_scope, "discount")
    offers = [p for p in offer_candidates if (p.get("discount") or 0) > 0]
    for offer in offers:
        if offer.get("data_status") != "Live catalogue":
            offer["data_status"] = "Saved offer — verify retailer"
    if not offers:
        st.info("No offer listings with a published discount are available in this view.")
    else:
        product_table(offers)

with category_tab:
    category_label = category if category != "All" else "All categories"
    st.subheader(f"All items — {category_label}")
    st.caption("This list includes every catalogue item in the selected category. It is not narrowed by the search box.")
    st.metric("Items in selected category", len(category_results))
    product_table(category_results)

with history_tab:
    st.subheader("Automatic price history")
    history_file = "data/pricescout_history.csv"
    try:
        history_df = pd.read_csv(history_file)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        history_df = pd.DataFrame(columns=["product_name", "store", "price", "collected_at", "source_url"])

    if "city" not in history_df.columns:
        history_df["city"] = "All Bahrain"
    else:
        history_df["city"] = history_df["city"].fillna("All Bahrain")

    if area != "All Bahrain":
        history_df = history_df[history_df["city"].isin([area, "All Bahrain"])].copy()
        history_df["city"] = history_df["city"].map(
            lambda city: area if city == area else "Bahrain-wide — not branch verified"
        )

    if history_df.empty:
        if area == "All Bahrain":
            st.info("No price-history observations have been saved yet. The daily collector will add Bahrain-wide observations after a successful catalogue collection.")
        else:
            st.info(f"No verified price-history observations are saved for {area}. Bahrain-wide observations are kept separate and are not shown as local prices.")
    else:
        history_df["collected_at"] = pd.to_datetime(history_df["collected_at"], errors="coerce", utc=True)
        history_products = sorted(history_df["product_name"].dropna().unique().tolist())
        selected = st.selectbox("Choose a product", history_products)
        view = history_df[history_df["product_name"] == selected].copy()
        fig = px.line(view, x="collected_at", y="price", color="store", markers=True,
                      title=f"{selected} — observed prices (BHD)")
        fig.update_layout(
            template="plotly_dark" if st.get_option("theme.base") == "dark" else "plotly_white",
            yaxis_title="Price (BHD)", xaxis_title="Observation date"
        )
        st.plotly_chart(fig, use_container_width=True)
        display = view.rename(columns={
            "product_name": "Product", "store": "Store", "price": "Price (BHD)",
            "collected_at": "Collected (UTC)", "city": "Area", "source_url": "Source"
        })
        st.dataframe(display.sort_values("Collected (UTC)", ascending=False), use_container_width=True, hide_index=True)
        st.caption(f"{len(view)} saved observations · Price history is updated automatically each day when the scheduled collection succeeds.")
    st.caption("Price history is built from verified daily catalogue observations.")


with stores_tab:
    st.subheader("Grocery stores across Bahrain")
    st.caption("Browse known supermarket locations by area. Store presence does not mean every branch carries every item; product prices are shown separately only when a retailer listing has been captured.")

    store_rows = [
        ("Nesto Supermarket — Askar branch", "Askar, Building 1493, Road 5228, Block 952 — branch location verified", "https://www.google.com/maps/search/?api=1&query=Nesto+Supermarket+Askar+Bahrain"),
        ("Ramez Supermarket — Askar branch", "Askar, Hawar Highway — branch location verified", "https://www.google.com/maps/search/?api=1&query=Ramez+Supermarket+Askar+Bahrain"),
        ("Riffa Mart — Askar", "Ras Zuwayed / Askar, Block 952, Road 5228 — local store listing", "https://www.google.com/maps/search/?api=1&query=Riffa+Mart+Askar+Bahrain"),
        ("Eazy Market — Askar", "Askar — local supermarket listing", "https://www.google.com/maps/search/?api=1&query=Eazy+Market+Askar+Bahrain"),
        ("Alosra", "Saar, Janabiyah, Amwaj Islands, Juffair, Riffa, Durrat Al Bahrain", "https://www.alosraonline.com/"),
        ("Nesto Hypermarket", "Hamad Town, Hamala, Manama, Riffa, Askar, Salmabad, Tubli, Muharraq", "https://www.google.com/maps/search/?api=1&query=Nesto+Hypermarket+Bahrain"),
        ("Midway Supermarket", "Diyar Al Muharraq, Hamala, Manama, Muharraq, Riffa, Arad, Zallaq", "https://www.google.com/maps/search/?api=1&query=Midway+Supermarket+Bahrain"),
        ("Mega Mart", "Samaheej, Manama, Juffair, Amwaj Islands, Muharraq", "https://www.google.com/maps/search/?api=1&query=Mega+Mart+Bahrain"),
        ("Al Jazira Supermarket", "Janabiyah, Adliya, Riffa, Bu Ashira, Al Jasra, Jannusan, Juffair", "https://www.aljazirasupermarkets.com/"),
        ("Al Muntazah", "Hamad Town, Muharraq, Arad, Hoora, Sitra, Isa Town, Riffa", "https://www.google.com/maps/search/?api=1&query=Al+Muntazah+Supermarket+Bahrain"),
        ("Carrefour", "Manama, Seef, Budaiya, Saar, Hamad Town, Riffa, Isa Town, Juffair, Arad", "https://www.carrefourbahrain.com/"),
        ("Ramez Hypermarket", "Riffa, Muharraq, Manama, Isa Town, Juffair, Arad, Askar", "https://www.google.com/maps/search/?api=1&query=Ramez+Hypermarket+Bahrain"),
        ("Ansar Gallery", "Tubli, Riffa, Muharraq, Manama, Juffair", "https://www.ansargallery.bh/"),
        ("The Sultan Center", "Hamad Town, Zayed Town, Bu Quwah", "https://www.google.com/maps/search/?api=1&query=The+Sultan+Center+Bahrain"),
        ("Aswaq Al Helli", "Tubli, A'ali, Daih", "https://www.google.com/maps/search/?api=1&query=Aswaq+Al+Helli+Bahrain"),
        ("LuLu Hypermarket", "Bahrain online catalogue; branch and delivery availability varies", "https://gcc.luluhypermarket.com/en-bh/"),
        ("HyperMax", "Bahrain online catalogue; delivery area confirmed at checkout", "https://www.hypermax.com.bh/"),
        ("Order Maza", "Online retailer; confirm delivery area at checkout", "https://ordermaza.com/"),
        ("Shefs", "Online retailer; confirm delivery area at checkout", "https://www.shef-s.com/"),
        ("Store To Door", "Online retailer; confirm delivery area at checkout", "https://storetodoor.bh/"),
        ("Lotus Food", "Online retailer; confirm delivery area at checkout", "https://lotusbh.odoo.com/"),
    ]
    stores_df = pd.DataFrame(store_rows, columns=["Store", "Known locations / coverage", "Store page"])
    if area != "All Bahrain":
        local_match = stores_df["Known locations / coverage"].str.contains(area, case=False, na=False)
        online_match = stores_df["Known locations / coverage"].str.contains("online retailer|online catalogue", case=False, na=False)
        stores_df = stores_df[local_match | online_match]
    st.dataframe(
        stores_df,
        use_container_width=True,
        hide_index=True,
        column_config={"Store page": st.column_config.LinkColumn("Store page", display_text="Open store")},
    )
    st.caption("Askar branch locations are listed separately where a public branch listing or address confirms the location. This verifies store presence only, not the prices or stock of individual products. Confirm product prices with the store before buying.")

with about_tab:
    st.subheader("About PriceScout")
    st.write("PriceScout is a Bahrain-focused grocery price research project. It normalizes pack sizes where possible, compares unit prices, and keeps a dated record of successfully collected public prices.")
    st.markdown("**Data integrity**")
    st.write("- Live data is separated from dated retailer listing snapshots.")
    st.write("- A product is not labelled as in stock unless a source confirms it.")
    st.write("- The collector does not bypass logins or access controls.")
    st.write("- Price history is appended by a scheduled daily GitHub Actions collector and stored in the repository.")
    st.markdown(f"**Project links:** [Live app]({APP_URL}) · [GitHub repository]({GITHUB_URL})")
    st.caption("Updated interface · Bahrain retail catalogue · Python + Streamlit")
