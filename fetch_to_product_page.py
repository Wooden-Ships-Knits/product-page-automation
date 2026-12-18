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

    def _master_data(self):
        values_md = setup._get_sheet_values(
            sheet_id=os.getenv("MASTER_DATA_ID"),
            worksheet_name=self.season_code,
            use_all_values=True,
        )

        def forward_fill(row):
            filled = []
            last = ""
            for cell in row:
                cell = cell.strip()
                if cell:
                    last = cell
                filled.append(last)

            return filled

        header_level_1 = forward_fill(values_md[9])
        header_level_2 = forward_fill(values_md[10])
        header_level_3 = forward_fill(values_md[11])
        rows = values_md[12:]
        combined_headers = []
        
        for h1, h2, h3 in zip(header_level_1, header_level_2, header_level_3):

            parts = []

            if h1.strip():
                parts.append(h1.strip())
            if h2.strip():
                parts.append(h2.strip())
            if h3.strip():
                parts.append(h3.strip())

            combined_name = " | ".join(parts)
            combined_headers.append(combined_name)

        df_md = pd.DataFrame(rows, columns=combined_headers)
        
        df_md = df_md[(df_md["FROM IM | DESCRIPTION"].str.casefold() == self.style.casefold()) &
                (df_md["FROM IM | COLOR"].str.casefold() == self.color.casefold())]

        return df_md

    def _master_data_wo_color(self):
        values_md = setup._get_sheet_values(
            sheet_id=os.getenv("MASTER_DATA_ID"),
            worksheet_name=self.season_code,
            use_all_values=True,
        )

        def forward_fill(row):
            filled = []
            last = ""
            for cell in row:
                cell = cell.strip()
                if cell:
                    last = cell
                filled.append(last)

            return filled

        header_level_1 = forward_fill(values_md[9])
        header_level_2 = forward_fill(values_md[10])
        header_level_3 = forward_fill(values_md[11])
        rows = values_md[12:]
        combined_headers = []
        
        for h1, h2, h3 in zip(header_level_1, header_level_2, header_level_3):

            parts = []

            if h1.strip():
                parts.append(h1.strip())
            if h2.strip():
                parts.append(h2.strip())
            if h3.strip():
                parts.append(h3.strip())

            combined_name = " | ".join(parts)
            combined_headers.append(combined_name)

        df_md = pd.DataFrame(rows, columns=combined_headers)
        
        df_md = df_md[df_md["FROM IM | DESCRIPTION"].str.casefold() == self.style.casefold()]
        
        return df_md


    def get_im_path(self):
        df_md = self._master_data()
        code = str(df_md['FROM IM | CODE'].iloc[0]).strip()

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
        df_md = self._master_data()
        code = str(df_md['FROM IM | CODE'].iloc[0]).strip()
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
        for c in self.colors:
            dfp= df[
                (df["Style"].str.casefold() == self.style.casefold()) &
                (df["Color"].str.contains(c, case=False, na=False))## need an adjustment for this when we
            ]
            # Filter to this style's category by the master-data K##/PK## prefix
            # (source of truth for K vs PK), not the season-computed self.cat_code.
            dfp = dfp[dfp["Lineitem sku"].str.contains(cat, case=False, na=False)]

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
        df = self._master_data()
        if df.empty:
            print("no matching style and color found in master data, trying to find with style only")
            df = self._master_data_wo_color()
            if df.empty:
                raise ValueError(
                    f"No master data row for style='{self.style}' (season='{self.season_code}'), even without color filter — can't build product."
                )
        row = df.iloc[0]

        width_updated_cols = [
            col for col in df.columns
            if "UPDATED SIZE" in col and "Width" in col
        ]

        width_original_cols = [
            col for col in df.columns
            if "ORIGINAL SIZE" in col and "Width" in col
        ]

        length_updated_cols = [
            col for col in df.columns
            if "UPDATED SIZE" in col and "Length" in col
        ]

        length_original_cols = [
            col for col in df.columns
            if "ORIGINAL SIZE" in col and "Length" in col
        ]

        if df["DEV | XL | (Y/N)"].iloc[0]=="Y":
            XL = True
            size_order = ["X/S", "S/M", "M/L", "X/L"]
        elif df["DEV | XL | (Y/N)"].iloc[0]=="N":
            XL = False
            size_order = ["X/S", "S/M", "M/L"]
        else: 
            XL = True
            size_order = ["X/S", "S/M", "M/L", "X/L"]

        def sort_by_size(cols):
            valid_cols = []

            for col in cols:
                size_name = col.split(" | ")[0].split(" - ")[0]
                if size_name in size_order:
                    valid_cols.append(col)

            return sorted(
                valid_cols,
                key=lambda x: size_order.index(
                    x.split(" | ")[0].split(" - ")[0]
                )
            )
        width_updated_cols = sort_by_size(width_updated_cols)
        width_original_cols = sort_by_size(width_original_cols)
        length_updated_cols = sort_by_size(length_updated_cols)
        length_original_cols = sort_by_size(length_original_cols)

        size_data = []

        for wu, wo, lu, lo in zip(
            width_updated_cols,
            width_original_cols,
            length_updated_cols,
            length_original_cols
        ):

            updated_width = str(row[wu]).strip()
            original_width = str(row[wo]).strip()

            updated_length = str(row[lu]).strip()
            original_length = str(row[lo]).strip()

            # Width fallback
            if updated_width:
                width = updated_width
            elif original_width:
                width = original_width
            else:
                width = "-"

            # Length fallback
            if updated_length:
                length = updated_length
            elif original_length:
                length = original_length
            else:
                length = "-"

            size_data.append((width, length))

        formatted_size_data = []

        for width, length in size_data:
            if width != "-":
                width = f"{float(width):.2f}"
            if length != "-":
                length = f"{float(length):.2f}"
            formatted_size_data.append((width, length))

        size_data = formatted_size_data

        if XL ==True: 
            print(size_data)
            (a, b), (c, d), (e, f), (g, h) = size_data
            if a=="-" or b=="-":
                print("one or more size(s) chart is/are empty")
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
<tr>
<td class="size-isi">X/S</td>
<td class="size-isi">2-4</td>
<td class="size-isi">{a}</td>
<td class="size-isi">{b}</td>
</tr>
<tr>
<td class="size-isi">S/M</td>
<td class="size-isi">6-8</td>
<td class="size-isi">{c}</td>
<td class="size-isi">{d}</td>
</tr>
<tr>
<td class="size-isi">M/L</td>
<td class="size-isi">10-12</td>
<td class="size-isi">{e}</td>
<td class="size-isi">{f}</td>
</tr>
<tr>
<td class="size-isi">X/L</td>
<td class="size-isi">14-16</td>
<td class="size-isi">{g}</td>
<td class="size-isi">{h}</td>
</tr>
<!-- MULAI EDIT SIZE SAMPAI SINI YAA -->
</tbody>
</table>
        """


        elif XL == False:
            print(size_data)
            (a, b), (c, d), (e, f) = size_data
            if a=="-" or b=="-":
                print("one or more size(s) chart is/are empty")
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
<tr>
<td class="size-isi">X/S</td>
<td class="size-isi">2-4</td>
<td class="size-isi">{a}</td>
<td class="size-isi">{b}</td>
</tr>
<tr>
<td class="size-isi">S/M</td>
<td class="size-isi">6-8</td>
<td class="size-isi">{c}</td>
<td class="size-isi">{d}</td>
</tr>
<tr>
<td class="size-isi">M/L</td>
<td class="size-isi">10-12</td>
<td class="size-isi">{e}</td>
<td class="size-isi">{f}</td>
</tr>
<!-- MULAI EDIT SIZE SAMPAI SINI YAA -->
</tbody>
</table>
        """  
        # print("success extract all available information")
        return metafield, size_order
    
    def get_price(self):
        df = self._master_data()
        if df.empty:
            print("no matching style and color found in master data, trying to find with style only")
            df = self._master_data_wo_color()

        def _first_value(pattern):
            if df.empty:
                return ""
            idx = df.columns.str.contains(pattern).argmax()
            return df.iat[0, idx]

        IM_price = _first_value("IM PRICE")
        latest_full_price = _first_value("LATEST FULL PRICE")
        full_price = _first_value("PB ADJUSTED FULL PRICE")
        latest_sale_price = _first_value("LATEST SALE PRICE")
        sale_price = _first_value("PB ADJUSTED SALE PRICE")

        if sale_price == "" or "N/A" in str(sale_price) or sale_price=="NO NEED FOR NOW":
            sale_price = latest_sale_price
            if sale_price == "" or "N/A" in str(sale_price) or sale_price=="NO NEED FOR NOW":
                sale_price = ""

        if full_price == "" or "N/A" in str(full_price) or full_price=="NO NEED FOR NOW":
            full_price = latest_full_price
            if full_price == "" or "N/A" in str(full_price) or full_price=="NO NEED FOR NOW":
                full_price = IM_price  

        if self.sale == False:
            sale_price = full_price
            full_price =""
            
        price = sale_price

        return full_price,price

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

        df_ssi = self._master_data()
        if df_ssi.empty:
            print("no matching style and color found in master data, trying to find with style only")
            df_ssi = self._master_data_wo_color()

        if not df_ssi.empty:
            if df_ssi["DEV | XL | (Y/N)"].iloc[0]=="N":
                tags = tags.replace("FILTERBY-X/L, L/XL, X/L, ","")

            if df_ssi["WEB | PRINTED | (Y/N)"].iloc[0] == "Y":
                tags += "hand printed, printed, "


            def _armhole(df, level):            # level = "UPDATED" or "ORIGINAL"
                for c in df.columns:
                    cu = str(c).upper()
                    if level in cu and "ARMHOLE" in cu:
                        v = df[c].iloc[0]
                        if pd.isna(v):
                            return ""
                        v = str(v).strip()
                        # '-' / 'N/A' are sheet placeholders meaning "no value"
                        return "" if v.upper() in ("", "-", "N/A", "NA") else v
                return ""                        # column missing -> treat as empty

            updated  = _armhole(df_ssi, "UPDATED")
            original = _armhole(df_ssi, "ORIGINAL")
            tag = (updated if updated else original).lower()
            if tag:                              # only tag when there is a real value
                tags += f"{tag}, "
            
        else:
            print("no matching style found in master data, skipping XL/printed tag adjustments")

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
    