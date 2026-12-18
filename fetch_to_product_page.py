from Setup import setup
import pandas as pd
import os
from dotenv import load_dotenv
from config.varia import IM_header
from pathlib import Path
import time
from Setup import tags_generator as t, generic_color_generator as gcg, setup
from datetime import datetime
load_dotenv(Path(__file__).parent / "Setup/.env", override=True)
sheet = setup.sheet
import requests
headers = setup.HEADERS
"""
This is for fetching all the information needed for a style
"""

# ---------------------------------------------------------------------------
# MASTER DATA SHEET (MASTER_DATA_ID, one tab per season: "F26", "S27", …)
#
# Layout since the Dec 2026 revamp:
#   row 1  group headers, merged (only the first cell of a group is filled):
#          FROM IM, PRICE, X/S - (2-4), S/M - (6-8), M/L - (10-12), X/L - 14-16), …
#   row 2  column names: CODE, DESCRIPTION, COLOR, F26 IM FULL PRICE, WIDTH CM, …
#   row 3+ one row per style/color
# Columns are named "<group> | <name>", e.g. "FROM IM | DESCRIPTION",
# "X/S - (2-4) | WIDTH CM". Look them up by name with _md_col(), not by group.
# ---------------------------------------------------------------------------
MD_SIZE_ORDER = ["X/S", "S/M", "M/L", "X/L"]
MD_SIZE_RANGE = {"X/S": "2-4", "S/M": "6-8", "M/L": "10-12", "X/L": "14-16"}
_MD_TABLE_CACHE = {}


def _clean_header(text):
    return " ".join(str(text).split())   # drops the "\n" and double spaces in header cells


def _number(value):
    """A positive number from a sheet cell ("$146", "54.5", "1,200"), else None.
    Placeholders like "N/A", "-", "sell directly as SALE" give None."""
    try:
        n = float(str(value).replace("$", "").replace(",", "").strip())
    except ValueError:
        return None
    return n if n > 0 else None


def _norm(text):
    """Key used to match style / color names: trimmed, single spaces, casefolded."""
    return " ".join(str(text).split()).casefold()


def _code_season(code):
    """Season number in an IM code: 'K57Y2W106' / 'PK57YP5W690' -> 57, else None."""
    code = str(code).strip().upper()
    digits = code[2:4] if code.startswith("PK") else code[1:3] if code.startswith("K") else ""
    return int(digits) if digits.isdigit() else None


def _master_table(season_code):
    """The whole season tab as a DataFrame.

    Parsed once per sheet read: the cache is keyed on the values list setup
    returns, so when the web app clears setup's sheet cache before a build, the
    next call re-reads the sheet and re-parses it instead of serving stale data.
    """
    values = setup._get_sheet_values(
        sheet_id=os.getenv("MASTER_DATA_ID"),
        worksheet_name=season_code,
        use_all_values=True,
    )
    cached = _MD_TABLE_CACHE.get(season_code)
    if cached is not None and cached[0] is values:
        return cached[1]

    # The column-name row is the one holding DESCRIPTION and COLOR (row 2 today);
    # the group row sits right above it.
    for h, row in enumerate(values[:20]):
        names = {_clean_header(c).upper() for c in row}
        if "DESCRIPTION" in names and "COLOR" in names:
            break
    else:
        raise ValueError(f"Master data tab '{season_code}': no header row with DESCRIPTION and COLOR")

    width = max(len(r) for r in values)
    pad = lambda r: list(r) + [""] * (width - len(r))
    group_row = pad(values[h - 1]) if h > 0 else [""] * width

    columns, keep, group = [], [], ""
    for i, (g, n) in enumerate(zip(group_row, pad(values[h]))):
        g, n = _clean_header(g), _clean_header(n)
        if g:
            group = g                       # merged group header: carry it right
        if not n:
            continue                        # spacer column
        name = f"{group} | {n}" if group else n
        base, k = name, 2
        while name in columns:              # keep names unique
            name, k = f"{base} ({k})", k + 1
        columns.append(name)
        keep.append(i)

    rows = [[str(pad(r)[i]).strip() for i in keep] for r in values[h + 1:]]
    df = pd.DataFrame(rows, columns=columns)
    df = df[df[_md_col(df, "DESCRIPTION")] != ""].reset_index(drop=True)
    _MD_TABLE_CACHE[season_code] = (values, df)
    return df


def _md_col(df, name, contains=False):
    """Column whose name (the part after the group) is `name`, or contains it."""
    for col in df.columns:
        leaf = col.rsplit(" | ", 1)[-1].upper()
        if (name.upper() in leaf) if contains else (leaf == name.upper()):
            return col
    raise KeyError(f"Master data has no column {'containing ' if contains else ''}'{name}'")


def _md_size_cols(df):
    """{"X/S": {"WIDTH CM": col, "LENGTH CM": col}, …} from the per-size groups."""
    out = {}
    for col in df.columns:
        group, _, leaf = col.rpartition(" | ")
        size = group.split(" - ")[0].strip()
        if size in MD_SIZE_ORDER and leaf.upper() in ("WIDTH CM", "LENGTH CM"):
            out.setdefault(size, {})[leaf.upper()] = col
    return out


class ProductInfo:
    def __init__(self,style, colors,season,sample , sale, sas):
        self.style = style
        self.color = colors[0]
        self.colors = colors
        self.season = season.title()
        self.sample = sample
        self.sale = sale
        self.seasonal_letter = season.split()[1][0]
        self.sas = sas
        self.season_code = self.seasonal_letter+season.split()[0]           # 26 SPRING -> S26

        # self.IM_path = f"/Users/woodenship/Library/CloudStorage/GoogleDrive-web@pt-infashion.com/Shared drives/PTIF SERVER/Collection/{self.season}/IM/{self.season_code} IM MASTER.xlsx"

        # self.IM_path = f"Copy of {self.season_code} IM MASTER.xlsx"
        self.sizes = ["X/S (2/4)", "S/M (6/8)", "M/L (10/12)", "X/L (14/16)"]
        if self.seasonal_letter=="S":
            self.cat_code = f"K{(int(season.split()[0])+ 2)*2}"
        elif self.seasonal_letter =="F":
            self.cat_code = f"K{(int(season.split()[0])+ 2)*2+1}"

    def title_and_desc(self):
        print("processing title page")
        title_page = f"{self.style}"
        sale_title_page = f"*SALE* - {self.style}"
        ############################## Thread Type  ####################################
        thread = self.style.split(" ")
        if thread[-1]=="COTTON" or thread[-1]=="MERCER":
            thread_comp = "<p>Composition: 60% cotton, 40% acrylic</p>"
        else:
            thread_comp = "<p>Composition: 76% acrylic, 12% Mohair and 12% Wool</p>"

        ############################## Sale desc  ####################################
        if self.sale == True and self.sample == True :
            sale_desc = """
            <p><meta charset="utf-8"><span data-mce-fragment="1">Sale items are FINAL SALE: No Returns, Refunds, or Exchanges. </span><span data-mce-fragment="1">&nbsp;</span><br data-mce-fragment="1"><span data-mce-fragment="1">Why is this on Sale? These pieces are knit as samples for our wholesale business. They have been handled during sales appointments, but they are carefully inspected before shipping.</span></p>
            """
        elif self.sale == True and self.sample == False:  
            sale_desc="""
            <p><meta charset="utf-8"><span data-mce-fragment="1">Sale items are FINAL SALE: No Returns, Refunds or Exchanges. </span><span data-mce-fragment="1"> </span><br data-mce-fragment="1"><span data-mce-fragment="1">Why is this on Sale? Sometimes a shopper changes their mind leaving us with perfectly fabulous sweaters, or we have extra yarn with which we knit new sweaters.</span></p>
            """
        else:
            sale_desc= ""

        if self.sale == True:
            title_page = sale_title_page

        return title_page, sale_title_page, sale_desc, thread_comp

    def _current_season_first(self, df):
        """A style/color can sit on several rows with different IM codes (sample vs
        production, or a code from an older season). Put the rows whose code is
        this tab's season (F26 -> K57/PK57) first, so every `.iloc[0]` takes those."""
        if df.empty:
            return df
        season = int(self.cat_code[1:])
        other = df[_md_col(df, "CODE")].map(_code_season) != season
        return df.iloc[other.argsort(kind="stable")]

    def _master_data(self):
        """Master-data rows for this style + color (case/whitespace-insensitive)."""
        df = _master_table(self.season_code)
        desc, color = _md_col(df, "DESCRIPTION"), _md_col(df, "COLOR")
        hit = (df[desc].map(_norm) == _norm(self.style)) & (df[color].map(_norm) == _norm(self.color))
        return self._current_season_first(df[hit])

    def _master_data_wo_color(self):
        """Master-data rows for this style, any color."""
        df = _master_table(self.season_code)
        desc = _md_col(df, "DESCRIPTION")
        return self._current_season_first(df[df[desc].map(_norm) == _norm(self.style)])

    def _style_rows(self):
        """This color's master-data row(s); falls back to the style's other colors
        (code, prices and measurements are per style, so any color row will do)."""
        df = self._master_data()
        if df.empty:
            print("no matching style and color found in master data, trying to find with style only")
            df = self._master_data_wo_color()
        return df

    def _has_xl(self):
        """The master data has no XL (Y/N) flag anymore: a style has X/L when any of
        its rows has an X/L measurement. If the style has no measurements at all we
        can't tell, so keep the old default (X/L included)."""
        df = self._master_data_wo_color()
        sizes = _md_size_cols(df)
        def measured(size):
            return any(_number(v) for col in sizes.get(size, {}).values() for v in df[col])
        if measured("X/L"):
            return True
        if any(measured(s) for s in MD_SIZE_ORDER):
            return False
        print(f"⚠️  No measurements in master data for {self.style} — assuming it has X/L.")
        return True

    def get_im_path(self):
        df_md = self._style_rows()
        code = str(df_md[_md_col(df_md, "CODE")].iloc[0]).strip()

        # CODE looks like 'K57CPE3W615' / 'PK57…' — the season number is exactly the
        # 2 digits right after the K/PK prefix; the rest is the style code.
        if code.startswith('PK'):
            code_number = int(code[2:4])
        elif code.startswith('K'):
            code_number = int(code[1:3])
        else:
            raise ValueError(f"Unexpected IM CODE format: {code!r}")

        season_name   = 'Fall' if code_number % 2 == 1 else 'Spring'   # title-case → right folder + letter
        season_number = code_number // 2 - 2                            # 56/57 → 26

        season_year = f"{season_number} {season_name}"    # "26 Fall"
        season_code = f"{season_name[0]}{season_number}"  # "F26"
        # Base dir adapts per host, path shape stays identical:
        #   Mac  -> default below (the Google Drive mount) = unchanged behaviour
        #   VM   -> set env IM_COLLECTION_BASE to a local cache dir; drive_sync
        #           downloads the workbook there before this file is read.
        base = os.getenv(
            "IM_COLLECTION_BASE",
            os.path.expanduser("~/Library/CloudStorage/GoogleDrive-web@pt-infashion.com/Shared drives/PTIF SERVER/Collection"),
        )
        return f"{base}/{season_year}/IM/{season_code} IM MASTER.xlsx"

    def header_finder(self) -> int:
        """Read the IM Master workbook and find the header row by locating the
        first cell in column A whose text is the word 'CAT'.

        Returns that row's 0-based position — i.e. a drop-in for the value pandas
        wants in read_excel(header=...), the same slot IM_header currently fills.
        (Excel's visible 1-based row number = returned value + 1.)
        """
        # Read ONLY column A, with no header, so every row keeps its natural
        # top-to-bottom position (0, 1, 2, …). Same workbook _IM_data reads.
        im_path = self.get_im_path()
        col_a = pd.read_excel(im_path, header=None, usecols="A").iloc[:, 0]

        for pos, value in col_a.items():          # pos is the 0-based row position
            if isinstance(value, str) and "CAT" in value.upper().split():
                return pos

        raise ValueError(f"'CAT' not found in column A of {im_path}")

    def _IM_data(self):
        return setup._read_excel_cached(self.get_im_path(), header=self.header_finder())
            
    def _ppa_data(self,worksheet_name):
        values = setup._get_sheet_values(
            sheet_id=os.getenv("PPA_SHEET_ID"),
            worksheet_name=worksheet_name,
            use_all_values=True,
        )
        return values

    def get_weight(self):
        """Weights per size from the IM Master. If they can't be read (style not in the
        IM, missing column, …) this does NOT stop the build: it flags it in the log and
        returns ([], []) — callers then fall back to weight 0 per size."""
        try:
            sizes, weights = self._get_weight_from_im()
            if not weights:
                raise ValueError("no matching IM rows")
            return sizes, weights
        except Exception as e:
            print("!" * 60)
            print(f"⚠️  WEIGHT NOT FOUND for {self.style} / {self.color} "
                  f"({type(e).__name__}: {e})")
            try:
                print(f"    IM file: {self.get_im_path()}")
            except Exception:
                pass   # the warning itself must never fail
            print("    → Fill in the weight MANUALLY in Shopify for this product.")
            print("!" * 60)
            return [], []

    def _get_weight_from_im(self):
        df_im = self._IM_data()
        WS_TAG_COLOR = df_im.columns[df_im.columns.str.contains("WS TAG COLOR", case=False, na=False)][0]
        # df_im = df_im[(df_im["DESCRIPTION"].str.contains(self.style, case=False,na=False)) &
        #     (df_im["WS TAG COLOR"].str.contains(self.color, case=False,na=False))]
        df_im = df_im[df_im["DESCRIPTION"].str.contains(self.style, case=False,na=False)]
        df_im = df_im[df_im[WS_TAG_COLOR].str.contains(df_im[WS_TAG_COLOR].iloc[0], case=False,na=False)]
        
        if self.sample ==True:
            df_im = df_im[df_im["DESCRIPTION"].str.contains('S/M', case=False, na=False)]

        weights = (df_im["PRE COMPONENT WT (PC WT)"].astype(float) * 1000).round().astype(int).tolist()
        # strip so sizes match get_metachart() keys ("X/S", not " X/S"), otherwise
        # weight_by_size.get(size) misses and every weight falls back to 0
        sizes = df_im["DESCRIPTION"].str.split("-").str[-1].str.strip().tolist()
        return sizes, weights

    def get_sizes(self):
        return ('X/S','S/M','M/L','X/L')
        ## this was added in newer vesion
        # we dont need this anymore though just let it be.

    def get_cat_code(self):
        """The K##/PK## category prefix exactly as written in master data
        'FROM IM | CODE' (e.g. 'K57CPE3W615' -> 'K57', 'PK57...' -> 'PK57').

        Source of truth for K-vs-PK and the season number — used to filter the
        UPC list, instead of the season-computed self.cat_code + sas flag.
        """
        df_md = self._style_rows()
        code = str(df_md[_md_col(df_md, "CODE")].iloc[0]).strip()
        if code.startswith('PK'):
            return code[:4]   # 'PK' + 2 digits
        elif code.startswith('K'):
            return code[:3]   # 'K' + 2 digits
        raise ValueError(f"Unexpected IM CODE format: {code!r}")

    def get_sku_barcode(self):
        if self.sample ==True:
            sheet_name = "SAMPLE UPC LIST"
        else:
            sheet_name = "PRODUCTION UPC LIST"

        values = setup._get_sheet_values(
        sheet_id=os.getenv("SKU_UPC_ID"),
        worksheet_name=sheet_name,
        use_all_values=True,
        )

        df = pd.DataFrame(values[5:], columns=values[4]) ### need to inform PPIC we should change the header row
        barcodes, skus = [], []
        cat = self.get_cat_code()   # K##/PK## from master data 'FROM IM | CODE'
        style_rows = df[df["Style"].map(_norm) == _norm(self.style)]
        for c in self.colors:
            # Exact color first: a substring match would also take other colorways
            # ("PURE SNOW" -> "MIRAGE/PURE SNOW", "BLACK" -> "BLACK HEATHERED").
            dfp = style_rows[style_rows["Color"].map(_norm) == _norm(c)]
            if dfp.empty:
                dfp = style_rows[style_rows["Color"].str.contains(c, case=False, na=False, regex=False)]
                if not dfp.empty:
                    print(f"⚠️  UPC list has no exact color '{c}' for {self.style}; using {sorted(set(dfp['Color']))}")
            # The UPC list often holds several codes for one style/color (sample vs
            # production, older seasons). Best: SKUs that start with this color's
            # full master-data CODE ('K57Y2W738-…'), current season first.
            sku = dfp["Lineitem sku"].astype(str).str.strip().str.upper()
            md = self._master_data_wo_color()
            md_c = md[md[_md_col(md, "COLOR")].map(_norm) == _norm(c)]
            exact = dfp.iloc[0:0]
            for code in dict.fromkeys(str(x).strip().upper() for x in (md_c if not md_c.empty else md)[_md_col(md, "CODE")]):
                exact = dfp[sku.str.startswith(code + "-")]
                if not exact.empty:
                    break
            # Else filter by the master-data K##/PK## prefix (source of truth for
            # K vs PK), not the season-computed self.cat_code. SKU must START with
            # it: 'K57' is also inside every 'PK57…' SKU.
            if exact.empty:
                exact = dfp[sku.str.startswith(cat.upper())]
            if exact.empty and not dfp.empty:
                exact = dfp[sku.str.contains(cat.upper(), regex=False)]
                if not exact.empty:
                    print(f"⚠️  No {cat} SKU in the UPC list for {self.style} / {c}; using {exact['Lineitem sku'].iloc[0]}")
            dfp = exact

            if self.sample == True:
                if dfp.empty:
                    print(f"No SAMPLE UPC row for style={self.style}, color={c}, cat_code={cat} — using blank SKU/barcode.")
                    barcode_val, sku_val = "", ""
                else:
                    barcode_val, sku_val = dfp["UPC Barcode"].iloc[0], dfp["Lineitem sku"].iloc[0]
                barcodes, skus = [0, barcode_val, 0, 0], [0, sku_val, 0, 0]
            else:
                if dfp.empty:
                    print(f"No PRODUCTION UPC row for style={self.style}, color={c}, cat_code={cat} — extending with blank SKU/barcode list.")
                    barcode, sku = [""] * 4, [""] * 4
                else:
                    barcode, sku = dfp["UPC Barcode"].tolist(), dfp["Lineitem sku"].tolist()
                    pad = 4 - len(sku)
                    if pad > 0:
                        barcode += [""] * pad
                        sku += [""] * pad
                barcodes.extend(barcode)
                skus.extend(sku)
        return barcodes, skus
    
    def get_generic_color(self):
        generic_colors = []
        values = self._ppa_data(worksheet_name='Color list')
        df = pd.DataFrame(values[1:], columns=values[0])
        color_list = self.color.split("/") if "/" in self.color else [self.color]
        for color in color_list:
            print(color)
            color = color.strip()
            matched_row = df[df['COLOR'].str.contains(color, case=False, na=False)]
            if not matched_row.empty:
                gc = matched_row['GENERIC COLOR (AI GENERATED)'].iloc[0]
                generic_colors.append(gc)
            else:
                print('Generic color not found. adding new color....')
                gc = gcg.gpt_choose_color(color)
                generic_colors.append(gc)
                df = pd.concat(
                    [df, pd.DataFrame([{"COLOR": color, "GENERIC COLOR (AI GENERATED)": gc }])],
                    ignore_index=True
                )

                sheet.values().update(
                spreadsheetId=os.getenv('PPA_SHEET_ID'),
                range='Color list!A2',
                valueInputOption="RAW",
                body={"values": df.fillna("").astype(str).values.tolist()}
                ).execute()

        return generic_colors

    def get_metachart(self):
        df_color = self._master_data()
        df_style = self._master_data_wo_color()
        if df_style.empty:
            raise ValueError(
                f"No master data row for style='{self.style}' (season='{self.season_code}'), even without color filter — can't build product."
            )
        if df_color.empty:
            print("no matching style and color found in master data, using the style's other colors for measurements")

        size_order = MD_SIZE_ORDER if self._has_xl() else MD_SIZE_ORDER[:3]
        size_cols = _md_size_cols(df_style)

        # Measurements are per style: take this color's row first, then fall back
        # to the style's other color rows when a cell is blank.
        rows = [r for _, r in df_color.iterrows()] + [r for _, r in df_style.iterrows()]

        def measure(size, kind):                 # kind = "WIDTH CM" / "LENGTH CM"
            col = size_cols.get(size, {}).get(kind)
            if col:
                for r in rows:
                    n = _number(r[col])
                    if n:
                        return f"{n:.2f}"
            return "-"

        size_data = [(measure(s, "WIDTH CM"), measure(s, "LENGTH CM")) for s in size_order]
        print(size_data)
        if "-" in size_data[0]:
            print("one or more size(s) chart is/are empty")

        size_rows = "\n".join(
            f"""<tr>
<td class="size-isi">{size}</td>
<td class="size-isi">{MD_SIZE_RANGE[size]}</td>
<td class="size-isi">{width}</td>
<td class="size-isi">{length}</td>
</tr>"""
            for size, (width, length) in zip(size_order, size_data)
        )
        metafield = f"""
<p>See our <a href="/pages/sizing-chart%20" target="_blank">Measuring Guide</a> for how to measure properly.</p>
<p>Measurements are in Centimeters.</p>
<table class="size" style="text-align: center;">
<colgroup> <col style="width: 60px;"> <col style="width: 60px;"> <col style="width: auto;"> <col style="width: auto;"> </colgroup>
<thead>
<tr>
<th class="size-head" colspan="2" style="text-align: center;">SIZE</th>
<th class="size-width">CHEST WIDTH (CM)</th>
<th class="size-width">LENGTH (CM)</th>
</tr>
</thead>
<tbody>
<!-- MULAI EDIT SIZE DARI SINI YAA -->
{size_rows}
<!-- MULAI EDIT SIZE SAMPAI SINI YAA -->
</tbody>
</table>
        """
        return metafield, size_order

    def get_price(self):
        """(compare-at price, price).

        Full price = PB ADJUSTED FULL PRICE, else <season> IM FULL PRICE.
        Sale price = PB ADJUSTED SALE PRICE, else <season> IM SALE PRICE.
        Cells that aren't a number (N/A, #REF!, "sell directly as SALE", …) are
        skipped. When the style/color has several rows, current-season rows are
        read first and a warning is printed if the rows disagree.
        """
        df = self._style_rows()
        if df.empty:
            print(f"⚠️  No master data row for {self.style} — no price.")

        def column(name):
            for n, contains in ((name, False), (name.split(" ", 1)[-1], True)):
                try:                         # exact first ("F26 IM FULL PRICE"),
                    return _md_col(df, n, contains=contains)
                except KeyError:             # then any "… IM FULL PRICE"
                    continue
            return None

        def first_price(*names):
            for name in names:
                col = column(name)
                values = [v.strip() for v in df[col]] if col else []
                prices = [v for v in values if _number(v)]
                if prices:
                    if len({_number(v) for v in prices}) > 1:
                        print(f"⚠️  {self.style} / {self.color}: rows disagree on {name} "
                              f"({', '.join(prices)}) — using {prices[0]}")
                    return prices[0]
            return ""

        full_price = first_price("PB ADJUSTED FULL PRICE", f"{self.season_code} IM FULL PRICE")
        sale_price = first_price("PB ADJUSTED SALE PRICE", f"{self.season_code} IM SALE PRICE")

        if self.sale == False:
            sale_price = full_price
            full_price = ""

        price = sale_price
        if not price:
            print(f"⚠️  PRICE NOT FOUND for {self.style} / {self.color} — set it manually in Shopify.")

        return full_price, price

    def get_SEL(self):
        #------------------ sale details
        if self.sale == True:
            sale_url = "sale-"
            sale_title = "SALE - "
            sale_shop = "SALE "

        else:
            sale_url = ""
            sale_title = ""
            sale_shop = ""

        #------------------ PAGE TITLE ------------------ 
        page_title =f"{sale_title}{self.style.title()} Sweater - {self.color.replace('/',' ').title()} | Wooden Ships"

        #------------- generic color fetch --------------
        generic_colors = self.get_generic_color()
        colors = self.color.split("/")
        text_generic_colors = []
        for i, c, in enumerate(generic_colors):
            if c.upper() in self.color.split("/")[i].upper():
                text_generic_colors.append("")
            else:
                text_generic_colors.append(f" {c}")

        print(text_generic_colors)

        #------------- meta description ---------------------
        if len(generic_colors) == 1:
            meta_desc = f"Shop the {sale_shop}{self.style.title()} Sweater in {colors[0].title()}{text_generic_colors[0].title()} at Wooden Ships. Free shipping for any full-price sweaters."
        elif len(generic_colors) == 2:
            meta_desc = f"Shop the {sale_shop}{self.style.title()} Sweater in {colors[0].title()}{text_generic_colors[0].title()} and {colors[1].title()}{text_generic_colors[1].title()} at Wooden Ships. Free shipping for any full-price sweaters."
        elif len(generic_colors)==3:
            meta_desc = f"Shop the {sale_shop}{self.style.title()} Sweater in {colors[0].title()}{text_generic_colors[0].title()}, {colors[1].title()}{text_generic_colors[1].title()}, and {colors[2].title()}{text_generic_colors[2].title()} at Wooden Ships. Free shipping for any full-price sweaters."

        #------------- url ---------------------
        product_url = self.style.lower().replace(" ", "-")
        color_url = self.color.lower().replace("/", " ")
        color_url  =  color_url.replace(" ","-")


    
        # url = f"{sale_url}{product_url}-sweater-{color_url}{text_generic_colors[0].replace(' ', '-').lower()}-{int(time.time())}" # doesnt need this method anymore
        url = f"{sale_url}{product_url}-sweater-{color_url}{text_generic_colors[0].replace(' ', '-').lower()}"
        
        return page_title, meta_desc, url

    def get_type(self): #look for better method
        if " V " in self.style:
            type = "V-Neck"
        elif "CREW" in self.style:
            type = "Crewneck"
        elif "CARDI" in self.style:
            type = "Cardigan"
        elif " T " in self.style:
            type = "T-Neck"
        elif " COLLAR " in self.style:
            type = "Collar"
        else: type = ""

        return type

    def get_tags(self):  
        tags = t.generate_tags(self.style,self.color)
        if self.sale == True:
            if self.sample == True:
                tags+="no-returns, Sample, Sale, Off, Garage, Discount, Disc, final-sale, "
            elif self.sas == True:
                tags+= "no-returns, Obsolete, Sale, Off, Garage, Discount, Disc, Open Stock, Open Obsolete, check-qty, final-sale, "
            else:
                tags +="no-returns, Stock, Sale, Off, Garage, Discount, Disc, Additional Stock, additional discontinue items, final-sale, "

        # "printed" tags come from the style name (tags_generator). The revamped
        # master data has no PRINTED / XL / ARMHOLE columns anymore.
        if self._master_data_wo_color().empty:
            print("no matching style found in master data, skipping XL tag adjustment")
        elif not self._has_xl():
            tags = tags.replace("FILTERBY-X/L, L/XL, X/L, ","")

        generic_color = self.get_generic_color()[0].title()

        if generic_color== "Purple":
            generic_color = f"{generic_color}, Violet"
        if generic_color== "White" or generic_color=="Black" or generic_color=="Grey" or generic_color=="Brown":
            generic_color = f"{generic_color}, Neutral, "
        if generic_color=="Grey":
            generic_color = f"{generic_color}, Gray"
        if generic_color=="Brown":
            generic_color = f"{generic_color}, Chocolate, Tan, Cream, Nude"

        tags +=f"{generic_color}, "

        # tags += f"Additional {datetime.now().strftime('%b %-d %Y')}, "

        return tags

    def get_NE_qty(self):
        df = self._ppa_data('NE STOCK')
        df = pd.DataFrame(df[1:], columns=df[0])
        df = df[
            df['style'].str.contains(self.style,case=False, na=False)&
            df['color'].str.contains(self.color, case=False, na=False)
        ]
        if df.empty:
            return [0, 0, 0, 0], ["", "", "", ""]
        sku_no_size = df['style_code'].iloc[0]+"-"+df['color'].iloc[0]
        skus = [sku_no_size+'-X/S',sku_no_size+'-S/M',sku_no_size+'-M/L',sku_no_size+'-X/L']
        qty_ne = [df['X/S'].iloc[0],df['S/M'].iloc[0],df['M/L'].iloc[0],df['X/L'].iloc[0]]
        return qty_ne, skus

    def get_BALI_qty(self):
        df = self._ppa_data('BALI STOCK')
        df = pd.DataFrame(df[1:], columns=df[0])
        df = df[
            df['style'].str.contains(self.style,case=False, na=False)&
            df['color'].str.contains(self.color, case=False, na=False)
        ]
        if df.empty:
            return [0, 0, 0, 0], ["", "", "", ""]
        sku_no_size = df['style_code'].iloc[0]+"-"+df['color'].iloc[0]
        skus = [sku_no_size+'-X/S',sku_no_size+'-S/M',sku_no_size+'-M/L',sku_no_size+'-X/L']
        qty_ba = [df['X/S'].iloc[0],df['S/M'].iloc[0],df['M/L'].iloc[0],0]
        return qty_ba, skus

    def get_sample_qty(self):
        df = self._ppa_data('NE SAMPLE STOCK')
        df = pd.DataFrame(df[1:], columns=df[0])
        df = df[
            df['style'].str.contains(self.style,case=False, na=False)&
            df['color'].str.contains(self.color, case=False, na=False)
        ]
        if not df.empty:
            qty = df['S/M'].iloc[0]
        else: 
            qty = 0
        return qty
    
    def fetch_barcode(self, skus):
        values = setup._get_sheet_values(
            sheet_id=os.getenv("SKU_UPC_ID"),
            worksheet_name="PRODUCTION UPC LIST",
            use_all_values=True
        )
        df = pd.DataFrame(values[5:], columns=values[4])

        sku_to_barcode = dict(zip(
            df['Lineitem sku'].astype(str).str.strip().str.upper(),
            df['UPC Barcode'].astype(str)
        ))

        barcodes = []
        for sku in skus:
            key = str(sku).strip().upper()
            barcodes.append(sku_to_barcode.get(key, ""))
        return barcodes

    def get_image(self):
        images = []
        values = self._ppa_data('Links storage')
        df = pd.DataFrame(values[1:],columns=values[0])

        product_name = f" {self.style} "
        product_name = product_name.replace(" COTTON ", " CT ") \
                                .replace(" CREW ", " CR ") \
                                .replace(" CHUNKY ", " CH ") \
                                .replace(" LIGHTWEIGHT ", " LW ")
        
        product_name = product_name.strip()

        for c in self.colors:
            color_raw = c.replace("/"," ")
            file_name_template = f"{product_name.lower().replace(' ','-')}__{color_raw.lower().replace(' ','-')}"

            dfc = df[df["Filename"].str.contains(file_name_template,case=False,na=False)]
            
            if dfc.empty:
                file_name_template_alter = f"{self.style.lower().replace(' ','-')}__{color_raw.lower().replace(' ','-')}"
                dfc = df[df["Filename"].str.contains(file_name_template_alter,case=False,na=False)]
            alt = color_raw.lower().replace(" ", "-")

            image = [
                {"src": url, "alt": alt}
                for url in dfc["URL"].tolist()
            ]

            if not image:
                print(f"!!!! No images found in Links storage for template: {file_name_template} and {file_name_template_alter}!!!")
            
            images.extend(image)

            
        return images 
    
    def get_image_from_files(self):
        images = []
        values = self._ppa_data('Links storage')
        df = pd.DataFrame(values[1:],columns=values[0])

        product_name = f" {self.style} "
        product_name = product_name.replace(" COTTON ", " CT ") \
                                .replace(" CREW ", " CR ") \
                                .replace(" CHUNKY ", " CH ") \
                                .replace(" LIGHTWEIGHT ", " LW ")
        
        product_name = product_name.strip()

        for c in self.colors:
            color_raw = c.replace("/"," ")
            file_name_template = f"{product_name.lower().replace(' ','-')}__{color_raw.lower().replace(' ','-')}"

            dfc = df[df["Filename"].str.contains(file_name_template,case=False,na=False)]
            
            if dfc.empty:
                file_name_template_alter = f"{self.style.lower().replace(' ','-')}__{color_raw.lower().replace(' ','-')}"
                dfc = df[df["Filename"].str.contains(file_name_template_alter,case=False,na=False)]
            alt = color_raw.lower().replace(" ", "-")

            dfc = dfc.sort_values("Filename")  # Ensure consistent order, adjust if needed

            image = [
                {"id": media_id, "alt": alt}
                for media_id in dfc["ID"].tolist()
                if str(media_id).strip()
            ]
            if not image:
                print(f"!!!! No images found in Links storage for template: {file_name_template} and {file_name_template_alter}!!!")
            
            images.extend(image)

        return images 
    