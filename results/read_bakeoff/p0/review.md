# Reading bake-off: review page

Grade with `python -m wenart.read_bakeoff grade --out <folder> --item ID --arm ARM --verdict right|wrong|partial`.

## Q1 region_class (12 items)

### q1-real11-r1

Image 1:

![q1-real11-r1](images/real11/region-r1.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "floor_plan"} - reader: geometry, confidence 0.7 |  |
| pod-agent | {"region_class": "section"} - The drawing is explicitly labeled "A - AKESİTİ" (Section A-A) at the bottom and displays a vertical cut through multiple storeys (from "2.BODRUM KAT" to "TERAS KAT") with corresponding level elevations. |  |
| pod-glm | {"region_class": "section"} - The drawing shows a vertical cut through the building with multiple storeys labeled (e.g., ZEMIN KAT, 1.BODRUM KAT, 1.NORMAL KAT, TERAS KAT) and internal structural elements like stairs and rooms, which is characteristic of a section view. |  |
| pod-qwen | {"region_class": "section"} - It shows a vertical cut through the building with multiple floors and staircases, labeled as 'A-AKESİTİ' which indicates a section view. |  |
| session_fable | {"region_class": "section"} - The title reads 'A-A KESİTİ ÖLÇEK 1/50' and the drawing shows storeys stacked vertically ('ZEMİN KAT', '1.NORMAL KAT' ... 'TERAS KAT', 'SIĞINAK') with level marks. |  |
| session_opus | {"region_class": "section"} - The region is titled "A-A KESİTİ" and cuts vertically through the storeys from "2.BODRUM KAT" to "TERAS KAT". |  |
| session_sonnet | {"region_class": "section"} - Titled 'A-A KESİTİ ÖLÇEK 1/50' with floor levels (ZEMİN KAT, 1.NORMAL KAT) and the roof drawn in vertical cut. |  |

### q1-real11-r13

Image 1:

![q1-real11-r13](images/real11/region-r13.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "site_plan"} - reader: geometry, confidence 0.7 |  |
| pod-agent | {"region_class": "floor_plan"} - The drawing displays a top-down layout of a single level, indicated by the 'ORTAK TERAS' (common terrace) label, room outlines, and multiple level markers (e.g., '+24.20', '+26.00') representing floor heights. |  |
| pod-glm | {"region_class": "floor_plan"} - The drawing shows labeled areas like 'ORTAK TERAS' (common terrace) and 'BINA TABAN HATTI' (building base line), typical of a floor plan of one storey. |  |
| pod-qwen | {"region_class": "floor_plan"} - It shows a horizontal layout with dimensions, elevations, and structural elements typical of a single storey plan. |  |
| session_fable | {"region_class": "site_plan"} - The region is a roof plan: tile hatching with "ÇATI EĞİMİ %35" slope arrows, "MAHYA KOTU", "YAĞMUR DERESİ", "BİNA TABAN HATTI" and "ORTAK TERAS", i.e. the building's roof outline seen from above, not a storey plan. |  |
| session_opus | {"region_class": "site_plan"} - It is the roof outline with "CATI EGIMI %35" slope arrows, "MAHYA KOTU", "YAGMUR DERESI" gutters and "BINA TABAN HATTI" footprint lines. |  |
| session_sonnet | {"region_class": "site_plan"} - Roof plan with 'CATI EGIMI %35', 'YAGMUR DERESI' and 'BINA TABAN HATTI' shows the building's roof outline. |  |

### q1-real12-r11

Image 1:

![q1-real12-r11](images/real12/region-r11.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "floor_plan"} - reader: geometry, confidence 0.7 |  |
| pod-agent | {"region_class": "section"} - The drawing displays a vertical cut through the building, showing multiple storeys, staircases, and foundation elements, which are characteristic features of a section view. |  |
| pod-glm | {"region_class": "section"} - The drawing shows a vertical cut through the building with multiple storeys and interior elements like staircases and structural grids, which is characteristic of a section view. |  |
| pod-qwen | {"region_class": "section"} - It shows a vertical cut through the building with multiple floors, staircases, and structural elements, as indicated by the drawn text 'KESTLER' and the cross-section symbols. |  |
| session_fable | {"region_class": "section"} - The region is titled 'KESİTLER' and shows two vertical cuts with stair flights, slabs and hatched ground. |  |
| session_opus | {"region_class": "section"} - The region shows two vertical cuts with storey levels and stair flights and is titled "KESİTLER". |  |
| session_sonnet | {"region_class": "section"} - The sheet is titled 'KESİTLER' and shows cut buildings with floor slabs, stairs in section and hatched ground. |  |

### q1-real12-r12

Image 1:

![q1-real12-r12](images/real12/region-r12.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "title_block"} - reader: geometry, confidence 0.9 |  |
| pod-agent | {"region_class": "elevation"} - The image displays four distinct vertical views of the building's exterior facades, showing window arrangements, rooflines, and ground levels, which are characteristic of architectural elevations. |  |
| pod-glm | {"region_class": "elevation"} - The drawing shows facade - like views of the building with horizontal lines representing floors and vertical lines representing the building's structure, which is characteristic of an elevation. |  |
| pod-qwen | {"region_class": "elevation"} - It shows the facade of the building with windows and architectural features, typical of an elevation drawing. |  |
| session_fable | {"region_class": "elevation"} - Four facade views side by side with window rows, level lines and "CEPHE" titles under each, no cut-through walls. |  |
| session_opus | {"region_class": "elevation"} - Four facade views with storey level lines and ground lines, each labelled "... CEPHE". |  |
| session_sonnet | {"region_class": "elevation"} - Four facade views side by side with window rows and level marks, labelled CEPHE. |  |

### q1-real13-r1

Image 1:

![q1-real13-r1](images/real13/region-r1.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "section"} - reader: title, confidence 0.99 |  |
| pod-agent | {"region_class": "section"} - The drawing is explicitly labeled "A-A KESİTİ" (Section A-A) and displays a vertical cut through the building showing multiple storeys (e.g., "1. KAT", "2. KAT") and internal elements like stairs and a central core labeled "ASANSÖR BOŞLUĞU". |  |
| pod-glm | {"region_class": "section"} - The drawing is labeled 'A-A KESİTİ' which means 'A-A Section' in Turkish, indicating it is a vertical cut through the building. |  |
| pod-qwen | {"region_class": "section"} - It shows a vertical cut through the building with labeled floors and structural elements, as indicated by the text 'A-A KESİTİ'. |  |
| session_fable | {"region_class": "section"} - The region is dominated by the two vertical cuts titled 'A-A KESİTİ Ö: 1/50' with storey labels from '3.BODRUM KAT' to 'ÇATI KAT' and the 'ASANSÖR BOŞLUĞU'; the small 'TERAS.(+13.30 KOTU) PLANI' is only a side insert. |  |
| session_opus | {"region_class": "section"} - The main view is a vertical cut titled "A-A KESITI O: 1/50" with storey labels from "3.BODRUM KAT" up to "ÇATI KAT". |  |
| session_sonnet | {"region_class": "section"} - The region carries a roof plan 'TERAS.(+13.30 KOTU) PLANI' on the left but is mostly the 'A-A KESITI Ö: 1/50' sections with storey level marks, so it is a section sheet. |  |

### q1-real13-r10

Image 1:

![q1-real13-r10](images/real13/region-r10.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "floor_plan"} - reader: title, confidence 0.99 |  |
| pod-agent | {"region_class": "floor_plan"} - The drawing displays a top-down view of a single storey with walls, furniture, and a legend titled 'MAHAL LİSTESİ' (Room List) listing rooms like 'Y. ODASI' (Living Room) and 'MUTFAK' (Kitchen). |  |
| pod-glm | {"region_class": "floor_plan"} - The drawing shows a detailed layout of rooms and spaces on a single level with dimensions, furniture symbols, and architectural elements typical of a floor plan of one storey. |  |
| pod-qwen | {"region_class": "floor_plan"} - It shows a top-down layout of rooms and spaces with dimensions and furniture placement, labeled as 'MAHAL LISTESİ' (Room List) in the legend, indicating a floor plan. |  |
| session_fable | {"region_class": "floor_plan"} - The region shows two mirrored apartments with furniture, a stair written 'MER.', level marks such as '+2.50' and a 'MAHAL LİSTESİ' room table, which is a plan of one storey. |  |
| session_opus | {"region_class": "floor_plan"} - The region shows one storey of two flats with walls, doors, kitchens, stairs and grid bubbles, with a MAHAL LISTESI room table beside it. |  |
| session_sonnet | {"region_class": "floor_plan"} - It shows plans of apartments with kitchens, bathrooms and living rooms plus a MAHAL LISTESI room list at the corner, the plan itself being the main content. |  |

### q1-real14-r1

Image 1:

![q1-real14-r1](images/real14/region-r1.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "site_plan"} - reader: title, confidence 0.99 |  |
| pod-agent | {"region_class": "site_plan"} - The drawing is explicitly labeled "VAZİYET PLANI 1/200" (Location Plan) and shows the building footprints (A BLOK, B BLOK) in relation to surrounding streets (YOL) and parking (OTOPARK). |  |
| pod-glm | {"region_class": "site_plan"} - The drawing shows labels like 'VAZİYET PLANI' (layout plan) and 'YERLEŞİM PLANI' (placement plan) with building footprints, streets, and site boundaries, which are characteristic of a site plan. |  |
| pod-qwen | {"region_class": "site_plan"} - The drawing shows the overall layout of the buildings (A BLOK, B BLOK) and surrounding streets (YOL(GÜNEY), YOL(KUZEY)) with scale 1/200, labeled as 'VAZİYET PLANI 1/200' and 'YERLEŞİM PLANI 1/200', which are site plans. |  |
| session_fable | {"region_class": "site_plan"} - The region is titled "VAZİYET PLANI 1/200" and "YERLEŞİM PLANI 1/200" and shows "A BLOK", "B BLOK", "OTOPARK" and the roads "YOL(kuzey)" and "YOL(GÜNEY)". |  |
| session_opus | {"region_class": "site_plan"} - The sheet is titled "VAZIYET PLANI 1/200" and "YERLESIM PLANI 1/200" with "YOL", "PARK", "OTOPARK" and the blocks on the plot. |  |
| session_sonnet | {"region_class": "site_plan"} - 'VAZIYET PLANI 1/200' and 'YERLESIM PLANI 1/200' show plots, roads and parking. |  |

### q1-real14-r2

Image 1:

![q1-real14-r2](images/real14/region-r2.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "floor_plan"} - reader: title, confidence 0.7 |  |
| pod-agent | {"region_class": "floor_plan"} - The title text at the bottom of the drawing explicitly reads "ZEMİN PLANI" (Turkish for Floor Plan) and indicates a level of "(+0.50)". |  |
| pod-glm | {"region_class": "floor_plan"} - The drawing is labeled '(+0.50)ZEMIN PLANI & Ö:1/50' which indicates a ground floor plan. |  |
| pod-qwen | {"region_class": "floor_plan"} - The drawing is labeled '(+0.50)ZEMİN PLANI' which means 'Ground Floor Plan' in Turkish, indicating it's a floor plan. |  |
| session_fable | {"region_class": "floor_plan"} - The title under the drawing reads '(+0.50)ZEMİN PLANI & Ö:1/50' and the region shows rooms, doors, furniture and axis bubbles of one storey. |  |
| session_opus | {"region_class": "floor_plan"} - The region shows one storey's rooms, doors and furniture with grid bubbles and the title (+0.50)ZEMIN PLANI & O:1/50. |  |
| session_sonnet | {"region_class": "floor_plan"} - The region is a furnished plan titled (+0.50)ZEMIN PLANI with grid circles, rooms, doors and furniture. |  |

### q1-real15-r1

Image 1:

![q1-real15-r1](images/real15/region-r1.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "floor_plan"} - reader: title, confidence 0.99 |  |
| pod-agent | {"region_class": "floor_plan"} - The title block text explicitly identifies the drawing as "ZEMIN KAT PLANI" (Ground Floor Plan), and the content shows a top-down layout of rooms, furniture, and parking spaces. |  |
| pod-glm | {"region_class": "floor_plan"} - The drawing is labeled 'ZEMIN KAT PLANI' (ground floor plan) and shows a layout of rooms and spaces on one storey of a building, including furniture and structural elements typical of a floor plan. |  |
| pod-qwen | {"region_class": "floor_plan"} - The drawing is labeled 'ZEMIN KAT PLANI' which means 'Ground Floor Plan' in Turkish, indicating it's a plan of one storey. |  |
| session_fable | {"region_class": "floor_plan"} - The sheet title reads 'ZEMİN KAT PLANI' with 'ÖLÇEK 1/50' and shows one storey with rooms, cars in the garage, furniture and a stair. |  |
| session_opus | {"region_class": "floor_plan"} - The region is one storey with rooms, cars, furniture and grid lines, titled ZEMIN KAT PLANI. |  |
| session_sonnet | {"region_class": "floor_plan"} - The sheet shows a furnished storey plan titled ZEMIN KAT PLANI with walls, doors, stairs and grid axes. |  |

### q1-real17-r1

Image 1:

![q1-real17-r1](images/real17/region-r1.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "site_plan"} - reader: geometry, confidence 0.7 |  |
| pod-agent | {"region_class": "section"} - The drawing is explicitly labeled "B-B KESİTİ" (B-B Section) and displays a vertical cut through the building showing multiple storeys (ZEMİN KATI, 1. KATI, 2. KATI, 3. KATI, ÇATI) with their respective floor levels. |  |
| pod-glm | {"region_class": "section"} - The drawing shows a vertical cut through the building with multiple storeys labeled (e.g., 1. KAT, 2. KAT, etc.) and structural details, identified as 'B-B KESİTİ' (B-B Section) at the bottom. |  |
| pod-qwen | {"region_class": "section"} - The drawing is labeled 'B-B KESİTİ' which means 'B-B Section' in Turkish, and it shows a vertical cut through the building with multiple floors and structural elements. |  |
| session_fable | {"region_class": "other"} - The region is a whole İSKİ water-connection sheet mixing a legend ('SU İSALE VE ŞEBEKE HARİTALARINDA KULLANILACAK ÖZEL İŞARETLER'), a title block ('İSTANBUL BÜYÜKŞEHİR BELEDİYE BAŞKANLIĞI'), a plot plan ('15 KOMŞU PARSEL', 'TEMİZ SU ŞEBEKE HATTI'), a 'DETAY Ö:1/50' and a 'B-B KESİTİ'. |  |
| session_opus | {"region_class": "other"} - The region is a whole sheet that mixes a symbol legend "KULLANILACAK ÖZEL İŞARETLER", a title block "İSKİ", a site plan "KOMŞU PARSEL", "B-B KESİTİ" and "DETAY". |  |
| session_sonnet | {"region_class": "other"} - A combined sheet with legend 'ÖZEL İŞARETLER', title block 'İSKİ', site plan and 'B-B KESİTİ' in one region. |  |

### q1-real19-r1

Image 1:

![q1-real19-r1](images/real19/region-r1.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "other"} - reader: none, confidence 0.0 |  |
| pod-agent | {"region_class": "floor_plan"} - The text labels 'B BLOK' and 'A BLOK' with area measurements (e.g., 'OTURUM 206 M2', 'NORMAL 289 M2') describe the layout and size of specific building blocks, which is characteristic of a floor plan. |  |
| pod-glm | {"region_class": "title_block"} - The drawing shows labeled blocks 'B BLOK 19582' and 'A BLOK 19581' with area measurements, which are typical of a title block on an architect's sheet frame. |  |
| pod-qwen | {"region_class": "floor_plan"} - It shows labeled areas (OTURUM, NORMAL) with square meter measurements, typical of a floor plan. |  |
| session_fable | {"region_class": "site_plan"} - It shows two building outlines on a plot labelled 'B BLOK 19582 OTURUM 206 M2 NORMAL 289 M2' and 'A BLOK 19581 OTURUM 172 M2 NORMAL 253 M2' inside a parcel boundary. |  |
| session_opus | {"region_class": "site_plan"} - It shows two building outlines on a plot, labelled "B BLOK 19582" and "A BLOK 19581" with "OTURUM" (footprint) areas. |  |
| session_sonnet | {"region_class": "site_plan"} - Two building outlines labelled 'B BLOK 19582' and 'A BLOK 19581' with OTURUM areas inside plot lines. |  |

### q1-real26-r12

Image 1:

![q1-real26-r12](images/real26/region-r12.jpg)

_Image 1: one region of a sheet, drawn from the DXF._

| arm | answer | grade |
|---|---|---|
| rules | {"region_class": "site_plan"} - reader: geometry, confidence 0.7 |  |
| pod-agent | {"region_class": "site_plan"} - The region is explicitly labeled 'VAZİYET VE KANAL PLANI' (Situation and Channel Plan) and displays the building's roof outline, plot boundaries, and street context. |  |
| pod-glm | {"region_class": "site_plan"} - The drawing shows a plot with building outlines, street elements, and site - related measurements, labeled as 'VAZİYET VE KANAL PLANI' (Site and Drainage Plan) which is typical for a site plan. |  |
| pod-qwen | {"region_class": "site_plan"} - The drawing includes a site plan with elevation markers, drainage details, and a compass rose, labeled 'VAZİYET VE KANAL PLANI' (Location and Drainage Plan). |  |
| session_fable | {"region_class": "site_plan"} - The region is titled "VAZİYET VE KANAL PLANI ÖLÇEK : 1/200" and shows the plot with "1160 SOKAK", "DÜKKAN GİRİŞİ" and "BİNA GİRİŞİ" with its "KANAL DETAYI". |  |
| session_opus | {"region_class": "site_plan"} - The region is titled "VAZIYET VE KANAL PLANI OLCEK : 1/200" with the plot, streets "1160 SOKAK" and level marks. |  |
| session_sonnet | {"region_class": "site_plan"} - The sheet has 'VAZIYET VE KANAL PLANI ÖLÇEK : 1/200' with a plot, street names and levels. |  |

## Q2 storey (6 items)

### q2-real11-r1

Image 1: the plan region.

![q2-real11-r1](images/real11/region-r1.jpg)

Image 2: the other plan regions of the sheet, numbered:

![q2-real11-r1](images/real11/thumbs-r1.jpg)

_Image 2 numbers 1 to 8._

| arm | answer | grade |
|---|---|---|
| rules | {"elevation_m": null, "repeat_of": null, "storey_name": ""} - no reading |  |
| pod-agent | {"elevation_m": null, "repeat_of": null, "storey_name": "6.NORMAL KAT"} - The plan is explicitly labeled "6.NORMAL KAT" on the left, and its unique layout (showing "MUTFAK" and "WC+BANYO" rooms) does not match the layouts of the other numbered plan regions (1-8) in Image 2. |  |
| pod-glm | {"elevation_m": null, "repeat_of": null, "storey_name": "A - Akesiti"} - The drawing is labeled 'A - Akesiti' at the bottom, and it is a sectional view (A-A kesiti) rather than a floor plan, so it does not repeat any of the numbered floor plans in Image 2. |  |
| pod-qwen | {"elevation_m": null, "repeat_of": null, "storey_name": "TERAS KAT"} - The text 'TERAS KAT' is written on the drawing, indicating it is the roof level. |  |
| session_fable | {"elevation_m": null, "repeat_of": null, "storey_name": "A-A KESİTİ"} - The region is titled 'A-A KESİTİ ÖLÇEK 1/50' and shows a vertical cut with storey labels 'ZEMİN KAT', '1.NORMAL KAT' to '6.NORMAL KAT', 'TERAS KAT' and '2.BODRUM KAT', so it is a section and repeats none of the plan thumbnails. |  |
| session_opus | {"elevation_m": null, "repeat_of": null, "storey_name": "A-A KESİTİ"} - The region is titled "A-A KESİTİ ÖLÇEK 1/50", a section through all floors from "2.BODRUM KAT" to "TERAS KAT", not a single storey plan, and no thumbnail is a copy of it. |  |
| session_sonnet | {"elevation_m": null, "repeat_of": null, "storey_name": "A-A KESİTİ"} - The region is the section titled 'A-A KESİTİ ÖLÇEK 1/50', showing many storeys at once, so it is not a single storey and repeats no plan. |  |

### q2-real12-r11

Image 1: the plan region.

![q2-real12-r11](images/real12/region-r11.jpg)

Image 2: the other plan regions of the sheet, numbered:

![q2-real12-r11](images/real12/thumbs-r11.jpg)

_Image 2 numbers 1 to 8._

| arm | answer | grade |
|---|---|---|
| rules | {"elevation_m": null, "repeat_of": null, "storey_name": ""} - no reading |  |
| pod-agent | {"elevation_m": null, "repeat_of": 2, "storey_name": "1. KAT PLANI"} - The title block at the bottom of the drawing reads "1. KAT PLANI" (1st Floor Plan), and the layout of the central core and surrounding rooms is identical to the plan shown in thumbnail 2. |  |
| pod-glm | {"elevation_m": null, "repeat_of": null, "storey_name": "null"} - Image 1 is a sectional view, not a floor plan, so it does not have a storey name, elevation mark, or repeat of another plan region as per the question's criteria for floor plans. |  |
| pod-qwen | {"elevation_m": null, "repeat_of": null, "storey_name": "GİRİŞ KATI"} - The text 'GİRİŞ KATI' is written on the drawing as the title for this floor plan. |  |
| session_fable | {"elevation_m": null, "repeat_of": null, "storey_name": "KESİTLER"} - The region is titled 'KESİTLER' and shows two building sections with stairs and ground hatching, not a storey plan, so it repeats none of the eight plan thumbnails. |  |
| session_opus | {"elevation_m": null, "repeat_of": null, "storey_name": "KESİTLER"} - The region is titled "KESİTLER" and shows two vertical sections, not a storey plan, so it names no single storey and repeats none of the numbered plan thumbnails. |  |
| session_sonnet | {"elevation_m": null, "repeat_of": null, "storey_name": "KESİTLER"} - The region is a sheet of vertical sections titled 'KESİTLER', not a storey plan, so no storey title, elevation mark or repeat applies. |  |

### q2-real13-r10

Image 1: the plan region.

![q2-real13-r10](images/real13/region-r10.jpg)

Image 2: the other plan regions of the sheet, numbered:

![q2-real13-r10](images/real13/thumbs-r10.jpg)

_Image 2 numbers 1 to 7._

| arm | answer | grade |
|---|---|---|
| rules | {"elevation_m": 7.9, "repeat_of": null, "storey_name": "2. Kat"} - reader: level L2 by title | right |
| pod-agent | {"elevation_m": 2.5, "repeat_of": 2, "storey_name": "PLAS. BOYA"} - The plan shows a level mark of '+2.50' and the room schedule in the bottom right corner lists 'PLAS. BOYA' (Paint Shop) as the location for this plan, which matches the layout of thumbnail 2. | wrong |
| pod-glm | {"elevation_m": null, "repeat_of": null, "storey_name": "MAHAL LİSTESİ"} - The drawing shows the title text 'MAHAL LİSTESİ' and the plan region is the main floor plan without any elevation mark or indication of repetition. | partial |
| pod-qwen | {"elevation_m": null, "repeat_of": null, "storey_name": "MAHAL LISTESİ"} - The drawing contains a 'MAHAL LISTESİ' table listing room types, indicating it is a legend or specification sheet, not a floor plan of a specific storey. | partial |
| session_fable | {"elevation_m": 7.9, "repeat_of": null, "storey_name": "(no title drawn)"} - No title text is drawn in the region; the stair hall carries the mark "+7.90" (the rooms also carry "+2.50"), and the identical typical-floor copies 1-3 of the sheet are separate storeys of the same layout, not this one drawn again. | right |
| session_opus | {"elevation_m": null, "repeat_of": 1, "storey_name": "not written"} - No title text is drawn for this typical apartment floor (only "+2.50" and "+7.90" marks), and its layout matches thumbnail 1 exactly. | partial |
| session_sonnet | {"elevation_m": null, "repeat_of": 1, "storey_name": "NORMAL KAT"} - The typical floor with MAHAL LISTESI matches thumbnails 1 to 3, which look identical. | partial |

### q2-real14-r20

Image 1: the plan region.

![q2-real14-r20](images/real14/region-r20.jpg)

Image 2: the other plan regions of the sheet, numbered:

![q2-real14-r20](images/real14/thumbs-r20.jpg)

_Image 2 numbers 1 to 8._

| arm | answer | grade |
|---|---|---|
| rules | {"elevation_m": 0.5, "repeat_of": 5, "storey_name": "Zemin Kat"} - reader: level L0 by title |  |
| pod-agent | {"elevation_m": 0.5, "repeat_of": 6, "storey_name": "ZEMİN PLANI"} - The title text on the plan is "(+0.50)ZEMİN PLANI", and thumbnail 6 in the second image has the identical title "(+0.50)ZEMİN PLANI". |  |
| pod-glm | {"elevation_m": 0.5, "repeat_of": null, "storey_name": "(+0.50)ZEMIN PLANI"} - The title text at the bottom of Image 1 is "(+0.50)ZEMIN PLANI Ö:1/50", and there is no indication that it repeats another plan region in the set. |  |
| pod-qwen | {"elevation_m": 0.5, "repeat_of": 5, "storey_name": "(+0.50)ZEMİN PLANI"} - The title text on Image 1 is identical to the title text on Image 2, region 5. |  |
| session_fable | {"elevation_m": 0.5, "repeat_of": 5, "storey_name": "(+0.50)ZEMİN PLANI"} - The title reads '(+0.50)ZEMİN PLANI Ö:1/50' and thumbnail 5 is the same ground plan titled '(+0.50)ZEMİN PLANI & Ö:1/50' with the same outline, courtyard hatch and stair. |  |
| session_opus | {"elevation_m": 0.5, "repeat_of": 5, "storey_name": "(+0.50)ZEMIN PLANI"} - The title (+0.50)ZEMIN PLANI O:1/50 matches thumbnail 5 (+0.50)ZEMIN PLANI & O:1/50, which shows the same plan. |  |
| session_sonnet | {"elevation_m": 0.5, "repeat_of": 5, "storey_name": "ZEMIN PLANI"} - The title reads (+0.50)ZEMIN PLANI Ö:1/50 and thumbnail 5 shows the same ground-floor plan titled (+0.50)ZEMIN PLANI & Ö:1/50. |  |

### q2-real15-r1

Image 1: the plan region.

![q2-real15-r1](images/real15/region-r1.jpg)

Image 2: the other plan regions of the sheet, numbered:

![q2-real15-r1](images/real15/thumbs-r1.jpg)

_Image 2 numbers 1 to 1._

| arm | answer | grade |
|---|---|---|
| rules | {"elevation_m": null, "repeat_of": null, "storey_name": "Zemin Kat"} - reader: level L0 by title |  |
| pod-agent | {"elevation_m": null, "repeat_of": null, "storey_name": "ZEMİN KAT PLANI"} - The title block on the left of the drawing explicitly reads "ZEMİN KAT PLANI" (Ground Floor Plan), and the thumbnail in image 2 shows a different layout (labeled "1. KAT PLANI"), so it is not a repeat. |  |
| pod-glm | {"elevation_m": null, "repeat_of": null, "storey_name": "ZEMIN KAT PLANI"} - The drawing shows the title text 'ZEMIN KAT PLANI' which identifies the storey, and there is no elevation mark or indication of repetition with another plan region. |  |
| pod-qwen | {"elevation_m": null, "repeat_of": null, "storey_name": "ZEMİN KAT PLANI"} - The title text on the drawing explicitly labels it as 'ZEMİN KAT PLANI'. |  |
| session_fable | {"elevation_m": null, "repeat_of": null, "storey_name": "ZEMİN KAT PLANI"} - The sheet title reads 'ZEMİN KAT PLANI' ('ÖLÇEK 1/50', 'PAFTA NO: 02') with no level mark for the storey, and the only other plan region is '1. KAT PLANI', a different storey. |  |
| session_opus | {"elevation_m": null, "repeat_of": null, "storey_name": "ZEMIN KAT PLANI"} - The title reads ZEMIN KAT PLANI with no elevation mark, and the only other plan, thumbnail 1, is the 1. KAT PLANI, a different storey. |  |
| session_sonnet | {"elevation_m": null, "repeat_of": null, "storey_name": "ZEMIN KAT PLANI"} - The title reads ZEMIN KAT PLANI with no elevation written, and the only other plan region is the 1. KAT PLANI, a different storey. |  |

### q2-real17-r3

Image 1: the plan region.

![q2-real17-r3](images/real17/region-r3.jpg)

Image 2: the other plan regions of the sheet, numbered:

![q2-real17-r3](images/real17/thumbs-r3.jpg)

_Image 2 numbers 1 to 4._

| arm | answer | grade |
|---|---|---|
| rules | {"elevation_m": null, "repeat_of": null, "storey_name": "Bodrum Kat"} - reader: level L-1 by title |  |
| pod-agent | {"elevation_m": null, "repeat_of": null, "storey_name": "DEPO"} - The plan is labeled with the text "DEPO" and shows an open layout with an "ASANSÖR KUYUSU" (elevator shaft) and stairs, which is distinct from the other numbered plans that show furnished rooms or different layouts. |  |
| pod-glm | {"elevation_m": null, "repeat_of": null, "storey_name": "DEPO"} - The drawing shows 'DEPO' as the storey name, with no elevation mark, and no indication it repeats another plan region. |  |
| pod-qwen | {"elevation_m": null, "repeat_of": null, "storey_name": "BODRUM KAT"} - The text 'BODRUM KAT' is written on the drawing, indicating the storey name. |  |
| session_fable | {"elevation_m": -2.8, "repeat_of": null, "storey_name": "BODRUM KAT"} - The level marks read "-2.80 BODRUM KAT" beside "DEPO a:70.00m2" and "DEPO a:71.00m2", and none of the thumbnails 1-4 (shop floor, typical floors, roof) is this basement. |  |
| session_opus | {"elevation_m": -2.8, "repeat_of": null, "storey_name": "BODRUM KAT"} - The plan shows "DEPO" rooms with the mark "-2.80 BODRUM KAT", and none of the thumbnails (shops, apartment floors, roof) repeats it. |  |
| session_sonnet | {"elevation_m": -2.8, "repeat_of": null, "storey_name": "BODRUM KAT"} - Rooms labelled DEPO with level marks '-2.80 BODRUM KAT', matching none of the thumbnails. |  |

## Q3 same_or_two (2 items)

### q3-real14-r27-r28

Image 1:

![q3-real14-r27-r28](images/real14/region-r27.jpg)

Image 2:

![q3-real14-r27-r28](images/real14/region-r28.jpg)

_Image 1 and image 2 are the two plan regions._

| arm | answer | grade |
|---|---|---|
| rules | {"relation": "two_storeys"} - reader: levels L7 and L8 |  |
| pod-agent | {"relation": "two_storeys"} - The title blocks explicitly label the plans as "(+21.50) TERAS KAT PLANI" and "(+24.00) TERAS KAT PLANI", indicating two different elevation levels. |  |
| pod-glm | {"relation": "revision_of_one_storey"} - The text at the bottom of each image shows different elevation marks (+21.50) and (+24.00), indicating they are different storey levels of the same building. |  |
| pod-qwen | {"relation": "two_storeys"} - The drawings are labeled as different elevation levels: '+21.50' and '+24.00', indicating two separate storeys. |  |
| session_fable | {"relation": "two_storeys"} - Image 1 is titled "(+21.50) TERAS KAT PLANI" and shows the stair with its treads in the core, image 2 is titled "(+24.00) TERAS KAT PLANI" and shows the closed roof of that core with "ANTEN", so they are two different levels, one above the other. |  |
| session_opus | {"relation": "two_storeys"} - The titles read "(+21.50) TERAS KAT PLANI" and "(+24.00) TERAS KAT PLANI": the first shows the stair room with its stair, the second the roof over it with "ANTEN", so they are two levels one above the other. |  |
| session_sonnet | {"relation": "two_storeys"} - Titles read '(+21.50) TERAS KAT PLANI' and '(+24.00) TERAS KAT PLANI', and the second shows the roof above the stair house, so they are different levels. |  |

### q3-real14-r9-r10

Image 1:

![q3-real14-r9-r10](images/real14/region-r9.jpg)

Image 2:

![q3-real14-r9-r10](images/real14/region-r10.jpg)

_Image 1 and image 2 are the two plan regions._

| arm | answer | grade |
|---|---|---|
| rules | {"relation": "two_storeys"} - reader: levels L7 and L8 |  |
| pod-agent | {"relation": "two_storeys"} - The title blocks explicitly label the plans as "(+21.50) TERAS KAT PLANI" and "(+24.00) TERAS KAT PLANI", indicating two different elevation levels. |  |
| pod-glm | {"relation": "two_storeys"} - The text at the bottom of each image shows different elevation marks: "(+21.50) TERAS KAT PLANI" for Image 1 and "(+24.00) TERAS KAT PLANI" for Image 2, indicating they are different storeys. |  |
| pod-qwen | {"relation": "two_storeys"} - The drawings are labeled as different elevation levels: '+21.50' and '+24.00', indicating two separate storeys. |  |
| session_fable | {"relation": "two_storeys"} - The titles read '(+21.50) TERAS KAT PLANI' and '(+24.00) TERAS KAT PLANI' and the upper one shows the roof over the lower one's rooms with an 'ANTEN', so they are two different levels. |  |
| session_opus | {"relation": "two_storeys"} - The titles "(+21.50) TERAS KAT PLANI" and "(+24.00) TERAS KAT PLANI" show different levels, the second being the roof over the first with an "ANTEN" on it. |  |
| session_sonnet | {"relation": "two_storeys"} - One plan is titled '(+21.50) TERAS KAT PLANI' and the other '(+24.00) TERAS KAT PLANI' with different content, a lower terrace and a higher roof level. |  |

## Q4 stacking (6 items)

### q4-real11-r12-r3

Image 1: the lower storey.

![q4-real11-r12-r3](images/real11/region-r12.jpg)

Image 2: the upper storey.

![q4-real11-r12-r3](images/real11/region-r3.jpg)

_Image 1 is the lower storey's plan, image 2 the upper storey's._

| arm | answer | grade |
|---|---|---|
| rules | {"shared_anchors": [{"kind": "stair", "name": "stair"}], "upper_plan_placement": "shifted"} - reader: registration axis_grid |  |
| pod-agent | {"shared_anchors": [{"kind": "grid_axis", "name": "4"}, {"kind": "grid_axis", "name": "6"}, {"kind": "grid_axis", "name": "7"}, {"kind": "grid_axis", "name": "8"}, {"kind": "grid_axis", "name": "9"}, {"kind": "grid_axis", "name": "10"}, {"kind": "grid_axis", "name": "12"}, {"kind": "grid_axis", "name": "C"}, {"kind": "grid_axis", "name": "D"}, {"kind": "grid_axis", "name": "F"}, {"kind": "grid_axis", "name": "G"}, {"kind": "stair", "name": "SAFT"}, {"kind": "lift_shaft", "name": "ASANSOR"}, {"kind": "named_room", "name": "BANYO"}], "upper_plan_placement": "same_place"} - The upper plan is aligned with the lower plan because the grid axes (e.g., 4, 6, 7, 8, 9, 10, 12, C, D, F, G) and the central core elements (SAFT, ASANSOR, BANYO) are in the same relative positions on both drawings. |  |
| pod-glm | {"shared_anchors": [{"kind": "grid_axis", "name": "A"}, {"kind": "grid_axis", "name": "B"}, {"kind": "grid_axis", "name": "C"}, {"kind": "grid_axis", "name": "D"}, {"kind": "grid_axis", "name": "E"}, {"kind": "grid_axis", "name": "F"}, {"kind": "grid_axis", "name": "G"}, {"kind": "grid_axis", "name": "H"}, {"kind": "grid_axis", "name": "K"}, {"kind": "grid_axis", "name": "L"}, {"kind": "stair", "name": "ASANSÖR"}, {"kind": "lift_shaft", "name": "ASANSÖR"}, {"kind": "named_room", "name": "SALON"}], "upper_plan_placement": "shifted"} - The upper plan is drawn in the same place as the lower, shifted, mirrored, or rotated, or unclear. The upper plan is drawn in the same place as the lower, shifted, mirrored, or rotated, or unclear. The upper plan is drawn in the same place as the lower, shifted, mirrored, or rotated, or unclear. |  |
| pod-qwen | {"shared_anchors": [{"kind": "grid_axis", "name": "A, B, C, D, E, F, G, H, K, L"}, {"kind": "stair", "name": "ASANSOR"}, {"kind": "lift_shaft", "name": "ASANSOR"}, {"kind": "named_room", "name": "SALON"}], "upper_plan_placement": "shifted"} - The grid axes A, B, C, D, E, F, G, H, K, L are aligned vertically between the two plans, but the upper plan is offset horizontally relative to the lower one, as shown by the different positioning of the stair and lift shaft, and the absence of direct vertical alignment of the salon. |  |
| session_fable | {"shared_anchors": [{"kind": "grid_axis", "name": "4, 6, 7, 8, 9, 10, 12"}, {"kind": "grid_axis", "name": "C, D, F, G"}, {"kind": "lift_shaft", "name": "ASANSOR (lower) under AS.MAK.DAİRESİ (upper)"}, {"kind": "stair", "name": "the two winding stairs beside the lift and SAFT"}, {"kind": "named_room", "name": "H.B."}, {"kind": "named_room", "name": "SAFT"}], "upper_plan_placement": "same_place"} - The upper plan 'C BLOK 8463 ADA 11 PARSEL' repeats axis bubbles 4, 6, 7, 8, 9, 10, 12 and C, D, F, G at the same crossings as the lower plan, with the lift 'ASANSOR' under 'AS.MAK.DAİRESİ' and the same stairs and 'SAFT'. |  |
| session_opus | {"shared_anchors": [{"kind": "grid_axis", "name": "4"}, {"kind": "grid_axis", "name": "6"}, {"kind": "grid_axis", "name": "7"}, {"kind": "grid_axis", "name": "8"}, {"kind": "grid_axis", "name": "9"}, {"kind": "grid_axis", "name": "10"}, {"kind": "grid_axis", "name": "12"}, {"kind": "grid_axis", "name": "C"}, {"kind": "grid_axis", "name": "D"}, {"kind": "grid_axis", "name": "F"}, {"kind": "grid_axis", "name": "G"}, {"kind": "stair", "name": "twin stairs between axes 6 and 10"}, {"kind": "other", "name": "section marks A and B"}], "upper_plan_placement": "same_place"} - Both plans carry the grid bubbles 4, 6, 7, 8, 9, 10, 12 and C, D, F, G and the section marks A and B in the same places, and the twin stairs sit on the same axes. |  |
| session_sonnet | {"shared_anchors": [{"kind": "grid_axis", "name": "4, 6, 7, 8, 9, 10, 12 and C, D, F, G"}, {"kind": "stair", "name": "twin winder stairs and the core stair"}, {"kind": "lift_shaft", "name": "ASANSOR"}], "upper_plan_placement": "same_place"} - Both plans carry the same circled axes 4 to 12 and C to G and the same ASANSOR and stair core in the centre, with the upper plan at the same place. |  |

### q4-real12-r1-r3

Image 1: the lower storey.

![q4-real12-r1-r3](images/real12/region-r1.jpg)

Image 2: the upper storey.

![q4-real12-r1-r3](images/real12/region-r3.jpg)

_Image 1 is the lower storey's plan, image 2 the upper storey's._

| arm | answer | grade |
|---|---|---|
| rules | {"shared_anchors": [], "upper_plan_placement": "unclear"} - reader: registration none |  |
| pod-agent | {"shared_anchors": [{"kind": "grid_axis", "name": "14"}, {"kind": "grid_axis", "name": "13"}, {"kind": "grid_axis", "name": "17"}, {"kind": "grid_axis", "name": "18"}, {"kind": "grid_axis", "name": "6"}, {"kind": "grid_axis", "name": "7"}, {"kind": "stair", "name": "MERDİVEN"}, {"kind": "lift_shaft", "name": "ASANSÖR"}, {"kind": "named_room", "name": "BİTMİSKOT KABAKOT"}], "upper_plan_placement": "same_place"} - The grid axis labels (e.g., 14, 13, 17, 18) and the overall building outline are in the same positions on both plans, and the north arrow points in the same direction. |  |
| pod-glm | {"shared_anchors": [{"kind": "grid_axis", "name": "1, 6, 7, 13, 14"}, {"kind": "stair", "name": "BITMISKOT KABAKOT"}, {"kind": "lift_shaft", "name": "JAHAM"}, {"kind": "named_room", "name": "BITMISKOT KABAKOT"}], "upper_plan_placement": "shifted"} - The upper plan shows landscaping and different room layouts, with the grid and anchors shifted relative to the lower plan's car parking and building structure. |  |
| pod-qwen | {"shared_anchors": [{"kind": "grid_axis", "name": "A"}, {"kind": "stair", "name": "BITMISKOT KABAKOT"}, {"kind": "lift_shaft", "name": "JAHAM"}, {"kind": "named_room", "name": "MAHAL"}], "upper_plan_placement": "same_place"} - The grid axis 'A' and the stair labeled 'BITMISKOT KABAKOT' are aligned vertically and horizontally between both plans, indicating the upper plan is drawn in the same place as the lower one. |  |
| session_fable | {"shared_anchors": [{"kind": "lift_shaft", "name": "ASANSÖR"}, {"kind": "stair", "name": "stairs at the four corners of the block"}, {"kind": "other", "name": "plot corner points 6, 7, 13, 14, 17, 18"}, {"kind": "other", "name": "section mark A-A"}, {"kind": "other", "name": "north arrow K"}], "upper_plan_placement": "same_place"} - Both '2. BODRUM KAT PLANI (-8.00 KOTU)' and 'ZEMİN KAT PLANI (±0.00 KOTU)' sit in the same site frame with the plot corners 6, 7, 13, 14, 17, 18, the ASANSÖR cores and corner stairs in the same position, so the upper plan is drawn in the same place. |  |
| session_opus | {"shared_anchors": [{"kind": "other", "name": "plot corner points 6, 7, 13, 14, 17, 18"}, {"kind": "other", "name": "section mark A-A"}, {"kind": "stair", "name": "corner stair cores and the two front stairs"}, {"kind": "lift_shaft", "name": "ASANSÖR"}], "upper_plan_placement": "same_place"} - Both plans sit in the same frame with the plot points "6", "7", "13", "14", "17", "18", the section arrows "A" and the "ASANSÖR" and stair cores at matching places. |  |
| session_sonnet | {"shared_anchors": [{"kind": "stair", "name": "stair core with two stair flights"}, {"kind": "lift_shaft", "name": "asansör shafts"}], "upper_plan_placement": "same_place"} - Both '-8.00 KOTU KAT PLANI' and '±0.00 KOTU KAT PLANI' show the same stair cores and lift shafts at the same positions inside the same site frame. |  |

### q4-real13-r11-r12

Image 1: the lower storey.

![q4-real13-r11-r12](images/real13/region-r11.jpg)

Image 2: the upper storey.

![q4-real13-r11-r12](images/real13/region-r12.jpg)

_Image 1 is the lower storey's plan, image 2 the upper storey's._

| arm | answer | grade |
|---|---|---|
| rules | {"shared_anchors": [{"kind": "stair", "name": "stair"}], "upper_plan_placement": "shifted"} - reader: registration stair |  |
| pod-agent | {"shared_anchors": [{"kind": "grid_axis", "name": "110"}, {"kind": "grid_axis", "name": "180"}, {"kind": "grid_axis", "name": "220"}, {"kind": "grid_axis", "name": "170"}, {"kind": "stair", "name": "MER"}, {"kind": "lift_shaft", "name": "Lift"}, {"kind": "named_room", "name": "Y.ODASI"}], "upper_plan_placement": "shifted"} - The upper plan is shifted to the right relative to the lower plan, as the grid axis '110' is located further to the right in the upper plan compared to the lower plan. |  |
| pod-glm | {"shared_anchors": [{"kind": "grid_axis", "name": "vertical grid lines"}, {"kind": "grid_axis", "name": "horizontal grid lines"}, {"kind": "stair", "name": "stair"}, {"kind": "lift_shaft", "name": "lift shaft"}, {"kind": "named_room", "name": "kitchen"}], "upper_plan_placement": "shifted"} - The upper plan is drawn in a shifted position relative to the lower one, as indicated by the different arrangement and location of rooms and structural elements, while grid lines and stair/lift shafts serve as shared anchors. |  |
| pod-qwen | (no answer) |  |
| session_fable | {"shared_anchors": [{"kind": "stair", "name": "MER. 16(16.87x25)"}, {"kind": "stair", "name": "MER. 15(20x25)"}, {"kind": "other", "name": "+2.50 level mark"}, {"kind": "other", "name": "MAHAL LİSTESİ table"}, {"kind": "other", "name": "north arrow K"}], "upper_plan_placement": "same_place"} - Both plans show the stairs 'MER. 16(16.87x25)' and 'MER. 15(20x25)', the '+2.50' mark and the 'MAHAL LİSTESİ' table in the same positions inside the same sheet frame, so the upper plan is drawn in the same place. |  |
| session_opus | {"shared_anchors": [{"kind": "stair", "name": "MER: 16(16.87x25)"}, {"kind": "stair", "name": "MER: 15(20x25)"}], "upper_plan_placement": "same_place"} - Both plans show the same unlabelled grid bubbles and the same stairs "MER: 16(16.87x25)" and "MER: 15(20x25)" in the same positions, with matching core dimension chains. |  |
| session_sonnet | {"shared_anchors": [{"kind": "stair", "name": "MER. 16(16.87x25)"}, {"kind": "stair", "name": "MER. 15(20x25)"}, {"kind": "grid_axis", "name": "unlabelled grid circles"}], "upper_plan_placement": "same_place"} - Both plans show the same grid circles and stair cores 'MER. 16' and 'MER. 15' at the same positions in the same sheet frame. |  |

### q4-real14-r9-r10

Image 1: the lower storey.

![q4-real14-r9-r10](images/real14/region-r9.jpg)

Image 2: the upper storey.

![q4-real14-r9-r10](images/real14/region-r10.jpg)

_Image 1 is the lower storey's plan, image 2 the upper storey's._

| arm | answer | grade |
|---|---|---|
| rules | {"shared_anchors": [{"kind": "stair", "name": "stair"}], "upper_plan_placement": "shifted"} - reader: registration outline_icp |  |
| pod-agent | {"shared_anchors": [{"kind": "grid_axis", "name": "A, B, C, D"}, {"kind": "stair", "name": "stair"}, {"kind": "lift_shaft", "name": "lift shaft"}, {"kind": "named_room", "name": "ANTEN"}], "upper_plan_placement": "same_place"} - The grid axes A, B, C, and D, the stair, the lift shaft, and the room labeled "ANTEN" are all in the same relative positions in both plans. |  |
| pod-glm | {"shared_anchors": [{"kind": "grid_axis", "name": "the horizontal axis labeled 632-1125-613"}, {"kind": "grid_axis", "name": "the vertical axis labeled 2105-515-170"}, {"kind": "named_room", "name": "terras"}], "upper_plan_placement": "shifted"} - The terras area and the grid axes are in the same position in both plans, but the interior rooms above the terras are shifted relative to the lower storey's interior rooms. |  |
| pod-qwen | {"shared_anchors": [{"kind": "grid_axis", "name": "K"}, {"kind": "grid_axis", "name": "B"}, {"kind": "grid_axis", "name": "G"}, {"kind": "grid_axis", "name": "D"}, {"kind": "stair", "name": "stair"}, {"kind": "lift_shaft", "name": "lift shaft"}, {"kind": "named_room", "name": "ANTEN"}], "upper_plan_placement": "same_place"} - The compass rose and grid axis labels (K, B, G, D) are identical in position and orientation, and the stair and lift shaft are aligned vertically, indicating the upper plan is drawn in the same place as the lower one. |  |
| session_fable | {"shared_anchors": [{"kind": "stair", "name": "the stair beside the core at the terrace edge"}, {"kind": "other", "name": "the diamond-hatched terrace and the striped roof slopes with the K north arrow"}, {"kind": "other", "name": "the unlabelled axis bubbles along the top"}], "upper_plan_placement": "same_place"} - '(+24.00) TERAS KAT PLANI' repeats the outline, the hatched terrace and the roof slope strips of '(+21.50) TERAS KAT PLANI' at the same place, with the roof box with 'ANTEN' sitting over the lower plan's rooms. |  |
| session_opus | {"shared_anchors": [{"kind": "other", "name": "section line B-B"}, {"kind": "other", "name": "section line A-A"}, {"kind": "other", "name": "outline of the terrace and roof edge"}], "upper_plan_placement": "same_place"} - (+21.50) TERAS KAT PLANI and (+24.00) TERAS KAT PLANI share the same B-B and A-A section marks, the same overall dimensions 2350 and 1125 and the same outline, with no grid labels written. |  |
| session_sonnet | {"shared_anchors": [{"kind": "other", "name": "overall outline of the terrace storey with dimension 2350 and the terrace area 1125"}], "upper_plan_placement": "same_place"} - The (+21.50) TERAS KAT PLANI and the (+24.00) TERAS KAT PLANI share the same outer outline and terrace hatch with identical dimensions 2350 and 1125 in the same place. |  |

### q4-real15-r1-r3

Image 1: the lower storey.

![q4-real15-r1-r3](images/real15/region-r1.jpg)

Image 2: the upper storey.

![q4-real15-r1-r3](images/real15/region-r3.jpg)

_Image 1 is the lower storey's plan, image 2 the upper storey's._

| arm | answer | grade |
|---|---|---|
| rules | {"shared_anchors": [{"kind": "stair", "name": "stair"}], "upper_plan_placement": "shifted"} - reader: registration outline_icp |  |
| pod-agent | {"shared_anchors": [{"kind": "grid_axis", "name": "1"}, {"kind": "grid_axis", "name": "10"}, {"kind": "grid_axis", "name": "11"}, {"kind": "grid_axis", "name": "12"}, {"kind": "grid_axis", "name": "13"}, {"kind": "grid_axis", "name": "14"}, {"kind": "grid_axis", "name": "15"}, {"kind": "grid_axis", "name": "16"}, {"kind": "grid_axis", "name": "17"}, {"kind": "grid_axis", "name": "18"}, {"kind": "grid_axis", "name": "19"}, {"kind": "grid_axis", "name": "2"}, {"kind": "grid_axis", "name": "3"}, {"kind": "grid_axis", "name": "4"}, {"kind": "grid_axis", "name": "5"}, {"kind": "grid_axis", "name": "6"}, {"kind": "grid_axis", "name": "7"}, {"kind": "grid_axis", "name": "8"}, {"kind": "grid_axis", "name": "9"}, {"kind": "stair", "name": "stair"}, {"kind": "lift_shaft", "name": "lift shaft"}, {"kind": "named_room", "name": "MUTFAK"}], "upper_plan_placement": "same_place"} - The grid axis labels (e.g., 1, 10, 11) and the position of the 'MUTFAK' room align identically in both plans, indicating the upper plan is drawn in the same place as the lower. |  |
| pod-glm | {"shared_anchors": [{"kind": "grid_axis", "name": "1-13"}, {"kind": "stair", "name": "stair"}, {"kind": "lift_shaft", "name": "lift shaft"}, {"kind": "named_room", "name": "bedroom"}], "upper_plan_placement": "shifted"} - The upper plan is shifted as indicated by the different layout of rooms and the stair location relative to the lower plan, with no rotation or mirroring. |  |
| pod-qwen | {"shared_anchors": [{"kind": "grid_axis", "name": "①"}, {"kind": "grid_axis", "name": "⑦"}, {"kind": "grid_axis", "name": "⑫"}, {"kind": "stair", "name": "Staircase"}, {"kind": "lift_shaft", "name": "Lift Shaft"}, {"kind": "named_room", "name": "Kitchen"}], "upper_plan_placement": "same_place"} - The grid axes ①, ⑦, and ⑫, the staircase, lift shaft, and kitchen are aligned identically in both plans, indicating the upper plan is drawn in the same place as the lower. |  |
| session_fable | {"shared_anchors": [{"kind": "grid_axis", "name": "A, B, C, D, E, F, G, H, I, J, K, L (top and bottom axis bubbles)"}, {"kind": "grid_axis", "name": "1 to 9 (side axis bubbles)"}, {"kind": "stair", "name": "the curved stair at the core and the straight stair beside it"}, {"kind": "other", "name": "the K north arrow and the '27884 ADA 1 PARSEL' sheet frame"}], "upper_plan_placement": "same_place"} - Both sheets ('ZEMİN KAT PLANI' pafta 02 and '1. KAT PLANI' pafta 03) carry the same lettered and numbered axis bubbles with the core stair at the same axis crossing, so the upper plan sits in the same place. |  |
| session_opus | {"shared_anchors": [{"kind": "grid_axis", "name": "A"}, {"kind": "grid_axis", "name": "B"}, {"kind": "grid_axis", "name": "C"}, {"kind": "grid_axis", "name": "D"}, {"kind": "grid_axis", "name": "E"}, {"kind": "grid_axis", "name": "F"}, {"kind": "grid_axis", "name": "G"}, {"kind": "grid_axis", "name": "H"}, {"kind": "grid_axis", "name": "K"}, {"kind": "grid_axis", "name": "1"}, {"kind": "grid_axis", "name": "2"}, {"kind": "grid_axis", "name": "3"}, {"kind": "grid_axis", "name": "4"}, {"kind": "grid_axis", "name": "5"}, {"kind": "grid_axis", "name": "6"}, {"kind": "grid_axis", "name": "7"}, {"kind": "grid_axis", "name": "8"}, {"kind": "grid_axis", "name": "9"}, {"kind": "stair", "name": "straight stair between grid lines 3 and 6"}], "upper_plan_placement": "same_place"} - ZEMIN KAT PLANI and 1. KAT PLANI carry the same lettered and numbered grid bubbles in the same order and the same stair, so the upper plan lies in the same place. |  |
| session_sonnet | {"shared_anchors": [{"kind": "grid_axis", "name": "grid circles A-L along the top and bottom and 1-9 along the sides"}, {"kind": "stair", "name": "main stair near the centre"}], "upper_plan_placement": "same_place"} - Both sheets (ZEMIN KAT PLANI and 1. KAT PLANI) share the same grid axis lettering and the same stair, with the upper plan on the same grid. |  |

### q4-real17-r6-r7

Image 1: the lower storey.

![q4-real17-r6-r7](images/real17/region-r6.jpg)

Image 2: the upper storey.

![q4-real17-r6-r7](images/real17/region-r7.jpg)

_Image 1 is the lower storey's plan, image 2 the upper storey's._

| arm | answer | grade |
|---|---|---|
| rules | {"shared_anchors": [{"kind": "stair", "name": "stair"}], "upper_plan_placement": "shifted"} - reader: registration axis_grid |  |
| pod-agent | {"shared_anchors": [{"kind": "grid_axis", "name": "1, 2, 3, 4, 5, 6, A, B, C, D, E, F, G, H, I"}, {"kind": "stair", "name": "MERDİVEN"}, {"kind": "lift_shaft", "name": "ASANSÖR"}, {"kind": "named_room", "name": "ANTRE"}], "upper_plan_placement": "same_place"} - The grid axes (1-6, A-I) and the central core elements (ASANSÖR, MERDİVEN, ANTRE) are aligned in the same relative positions on both plans. |  |
| pod-glm | {"shared_anchors": [{"kind": "grid_axis", "name": "A, B, C, D, E, F, G, H, I"}, {"kind": "stair", "name": "ASANSOR"}, {"kind": "lift_shaft", "name": "ASANSOR"}, {"kind": "named_room", "name": "SALON"}], "upper_plan_placement": "shifted"} - The grid axis labels and room names are in the same positions, but the overall layout is shifted horizontally and vertically compared to the lower plan, as seen in the different room dimensions and positions. |  |
| pod-qwen | {"shared_anchors": [{"kind": "grid_axis", "name": "A, B, C, D, E, F, G, H, I"}, {"kind": "stair", "name": "ASANSÖR"}, {"kind": "lift_shaft", "name": "ASANSÖR"}, {"kind": "named_room", "name": "SALON"}], "upper_plan_placement": "same_place"} - The grid axes A through I and the ASANSÖR (lift shaft) are aligned vertically and horizontally between the two plans, indicating the upper plan is drawn in the same place as the lower one. |  |
| session_fable | {"shared_anchors": [{"kind": "grid_axis", "name": "1, 2, 3, 4, 5, 6"}, {"kind": "grid_axis", "name": "A, B, C, D, E, F, G, H, I"}, {"kind": "stair", "name": "17X17.64 stair"}, {"kind": "lift_shaft", "name": "ASANSÖR / MAKİNE DAİRESİ"}, {"kind": "named_room", "name": "ANTRE"}, {"kind": "other", "name": "HALİL FAHRİ ORMAN CAD.NO:101 and 3023.SK.NO:32"}], "upper_plan_placement": "same_place"} - The grid bubbles 1-6 and A-I, the winder stair '17X17.64', the lift ('ASANSÖR' below, 'MAKİNE DAİRESİ' above) and the street names 'HALİL FAHRİ ORMAN CAD.NO:101' / '3023.SK.NO:32' sit in the same place on both plans. |  |
| session_opus | {"shared_anchors": [{"kind": "grid_axis", "name": "1"}, {"kind": "grid_axis", "name": "2"}, {"kind": "grid_axis", "name": "3"}, {"kind": "grid_axis", "name": "4"}, {"kind": "grid_axis", "name": "5"}, {"kind": "grid_axis", "name": "6"}, {"kind": "grid_axis", "name": "A"}, {"kind": "grid_axis", "name": "B"}, {"kind": "grid_axis", "name": "C"}, {"kind": "grid_axis", "name": "D"}, {"kind": "grid_axis", "name": "E"}, {"kind": "grid_axis", "name": "F"}, {"kind": "grid_axis", "name": "G"}, {"kind": "grid_axis", "name": "H"}, {"kind": "grid_axis", "name": "I"}, {"kind": "stair", "name": "winder stair 17X17.64"}, {"kind": "lift_shaft", "name": "ASANSÖR"}, {"kind": "other", "name": "3023.SK.NO:32 / HALİL FAHRİ ORMAN CAD.NO:101"}], "upper_plan_placement": "same_place"} - Both plans carry the same grid bubbles "1"-"6" and "A"-"I", the same stair "(17X17.64Rh=300/27)" and the lift core at the same axes. |  |
| session_sonnet | {"shared_anchors": [{"kind": "grid_axis", "name": "A-I and 1-6"}, {"kind": "stair", "name": "winder stair beside ASANSÖR"}, {"kind": "lift_shaft", "name": "ASANSÖR"}], "upper_plan_placement": "same_place"} - Grid circles A to I and 1 to 6, the ASANSÖR shaft and the winder stair sit at the same place in the +9.50 plan and the roof plan above. |  |

## Q5 wall_or_notation (4 items)

### q5-real11-L-1-dbf390

Image 1:

![q5-real11-L-1-dbf390](images/real11/q5-real11-L-1-dbf390.jpg)

_Image 1: a crop of a plan; the highlighted line set is drawn in red._

| arm | answer | grade |
|---|---|---|
| rules | {"line_class": "notation"} - reader: the decision logged for this line set | partial |
| pod-agent | {"line_class": "stair"} - The highlighted red lines form the parallel treads of a flight of stairs, which is explicitly labeled with the text "RAMPA" (ramp/stair flight) and a slope of "%%% 14". | wrong |
| pod-glm | {"line_class": "double_wall_one"} - The red highlighted lines are two parallel lines representing the two faces of a single wall, as seen in architectural plans where double walls are drawn with two lines. | wrong |
| pod-qwen | {"line_class": "notation"} - The red line is labeled with "%%% 14 RAMPA" indicating it is a ramp notation. | partial |
| session_fable | {"line_class": "other"} - The two red lines are the long side edges of the sloping path written 'RAMPA' with its '%14' slope mark and 'APT.GİRİŞİ', running from the garden to the level mark '-0.50' at the entrance, not a wall. | right |
| session_opus | {"line_class": "notation"} - The red lines are dimension lines with ticks carrying the texts 360, 260, 190 and 150 along the APT.GIRISI ramp. | partial |
| session_sonnet | {"line_class": "notation"} - The red lines are dimension lines with end ticks beside the RAMPA, the longer one running along the ramp width and the shorter one along APT.GIRISI. | partial |

### q5-real14-L0-4d9c79

Image 1:

![q5-real14-L0-4d9c79](images/real14/q5-real14-L0-4d9c79.jpg)

_Image 1: a crop of a plan; the highlighted line set is drawn in red._

| arm | answer | grade |
|---|---|---|
| rules | {"line_class": "notation"} - reader: the decision logged for this line set | wrong |
| pod-agent | {"line_class": "wall"} - The red lines form a continuous, straight boundary enclosing the 'ELEK-SOH' fixture, which is the standard representation for a wall face in this plan. | right |
| pod-glm | {"line_class": "wall"} - The highlighted red line set is part of the wall structure, as indicated by the surrounding wall dimensions and the typical representation of a wall's face or centre line in architectural plans. | right |
| pod-qwen | {"line_class": "notation"} - The red line is a dimension line labeled 'K180/210', indicating a measurement, not a structural element. | wrong |
| session_fable | {"line_class": "wall"} - The red vertical line with its short return at the top is the face of the partition wall between the room and the bathroom whose door is written 'K180/210' and whose basin and shower are drawn beside it. | right |
| session_opus | {"line_class": "wall"} - The red lines follow the faces of the partition next to the K180/210 shower room where it ends at the hall, so they are wall faces. | right |
| session_sonnet | {"line_class": "double_wall_one"} - The two red lines are the two faces of one thin shower-room wall next to the K180/210 door, drawn as a pair of lines. | right |

### q5-real15-L1-f1a273

Image 1:

![q5-real15-L1-f1a273](images/real15/q5-real15-L1-f1a273.jpg)

_Image 1: a crop of a plan; the highlighted line set is drawn in red._

| arm | answer | grade |
|---|---|---|
| rules | {"line_class": "notation"} - reader: the decision logged for this line set |  |
| pod-agent | {"line_class": "furniture"} - The highlighted red symbol is a rectangle with an 'X' inside, which is the standard architectural notation for a piece of furniture (such as a table or cabinet) in a floor plan. |  |
| pod-glm | {"line_class": "furniture"} - The highlighted red line set is a square with cross lines, which is a common symbol for a cabinet or similar furniture in architectural plans. |  |
| pod-qwen | {"line_class": "notation"} - It is a red square with crossed lines, a standard symbol for a door in architectural drawings. |  |
| session_fable | {"line_class": "other"} - The red lines form a square with crossed diagonals set against the bathroom wall below the tub, a shaft or column symbol like the "X" square beside it, not a wall face, dimension or furniture. |  |
| session_opus | {"line_class": "other"} - The red set is a small box with crossed diagonals outside the facade wall, a shaft or flue symbol, not a wall or notation. |  |
| session_sonnet | {"line_class": "other"} - A square box with crossed diagonals marks a shaft or chimney symbol beside the wall, not a wall or notation. |  |

### q5-real17-L-1-110907

Image 1:

![q5-real17-L-1-110907](images/real17/q5-real17-L-1-110907.jpg)

_Image 1: a crop of a plan; the highlighted line set is drawn in red._

| arm | answer | grade |
|---|---|---|
| rules | {"line_class": "wall"} - reader: the decision logged for this line set | right |
| pod-agent | {"line_class": "notation"} - The red line is a dimension line with the value '10' indicating a measurement. | wrong |
| pod-glm | {"line_class": "furniture"} - The red highlighted line set is within the WC (water closet) room, corresponding to the outline of a fixture (likely a sink or countertop) which is furniture. | wrong |
| pod-qwen | {"line_class": "notation"} - The red line is a dimension line with the number '100' next to it, indicating a measurement. | wrong |
| session_fable | {"line_class": "wall"} - The red line is the face of the thin partition wall that closes the room written 'WC a:1.44m2' on its upper side, between the door '80/210' and the hatched outer wall. | right |
| session_opus | {"line_class": "notation"} - The red line carries tick marks and the dimension text 10 over the WC, so it is a dimension line. | wrong |
| session_sonnet | {"line_class": "wall"} - The red line is the thin 10 cm partition face enclosing the WC a:1.44m2 beside its hatched outer wall. | right |

## Q6 opening_type (5 items)

### q6-real11-L0-218d32

Image 1:

![q6-real11-L0-218d32](images/real11/q6-real11-L0-218d32.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"opening_type": "door"} - reader: d_L0_007 door |  |
| pod-agent | {"opening_type": "door"} - The red ring encloses a door leaf and its swing arc, indicated by the dimension '90/220' (90cm door, 220cm opening) and the standard door symbol. |  |
| pod-glm | {"opening_type": "opening"} - The red ring marks a doorless passage (opening) as indicated by the wall line and lack of door elements in the marked area |  |
| pod-qwen | {"opening_type": "opening"} - The red ring marks a gap in the wall line with no door or window symbol, and the text 'DUS' nearby indicates it's part of a bathroom layout, suggesting an opening for access. |  |
| session_fable | {"opening_type": "door"} - The ring covers the door symbol labelled '90/220' with its swing arc in the wall between the corridor and the room above, beside 'DUS 3.00M2'. |  |
| session_opus | {"opening_type": "door"} - The ring sits on the wall gap with a door leaf and swing arc labelled "90/220". |  |
| session_sonnet | {"opening_type": "door"} - A 90/220 door symbol with its swing arc sits in the gap of the wall. |  |

### q6-real13-L3-c6ad5b

Image 1:

![q6-real13-L3-c6ad5b](images/real13/q6-real13-L3-c6ad5b.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"opening_type": "door"} - reader: d_L3_001 door |  |
| pod-agent | {"opening_type": "opening"} - The red ring highlights a break in the wall line between the kitchen and the adjacent room, with no door swing arc or window frame symbols drawn, indicating a doorless passage. |  |
| pod-glm | {"opening_type": "opening"} - The red ring marks a doorless passage (opening) as indicated by the dashed line and lack of door symbol in the wall line. |  |
| pod-qwen | {"opening_type": "opening"} - The red ring marks a gap in the wall line with no door or window symbol, indicating an opening (a doorless passage). |  |
| session_fable | {"opening_type": "door"} - The ring marks a gap in the wall with a door leaf and a dashed swing arc opening into the room below, beside the "MER: 15(20x/25)" stair hall. |  |
| session_opus | {"opening_type": "door"} - A gap in the wall line with a dashed door leaf and swing arc opens from the hall into the kitchen. |  |
| session_sonnet | {"opening_type": "door"} - A dashed door swing arc is drawn in the wall gap at the ring. |  |

### q6-real14-L1-8ea188

Image 1:

![q6-real14-L1-8ea188](images/real14/q6-real14-L1-8ea188.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"opening_type": "opening"} - reader: o_L1_004 opening | right |
| pod-agent | {"opening_type": "closed_wall"} - The wall line is continuous and solid at the marked location, with no breaks, door swings, or window symbols indicating an opening. | wrong |
| pod-glm | {"opening_type": "opening"} - The red ring marks a gap in the wall line with no door or window symbol, indicating a doorless passage. | right |
| pod-qwen | {"opening_type": "opening"} - The red ring marks a gap in the wall line with no symbol for a door or window, indicating an opening. | right |
| session_fable | {"opening_type": "opening"} - Between the short wall stub and the hatched column the wall thickness stops and only the thin line under the dimension '323' continues, with no door swing or window lines drawn, so it is a doorless passage. | right |
| session_opus | {"opening_type": "opening"} - The ring marks a gap between two wall stubs at the stair landing, with no door leaf, swing arc or window lines. | right |
| session_sonnet | {"opening_type": "closed_wall"} - The wall line runs continuously there with only a small pilaster notch beside a hatched column and no door or window symbol. | wrong |

### q6-real15-L0-9fd02b

Image 1:

![q6-real15-L0-9fd02b](images/real15/q6-real15-L0-9fd02b.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"opening_type": "opening"} - reader: o_L0_008 opening |  |
| pod-agent | {"opening_type": "window"} - The symbol within the red ring is a standard architectural window representation (a thin line with a central mullion), and it is labeled with the text 'CK3 410/240', where 'CK' is a common abbreviation for a window (e.g., from French 'châssis' or similar) and the numbers denote its dimensions. |  |
| pod-glm | {"opening_type": "door"} - The red ring marks a circular element labeled 'CK3 410/240' within a wall line, which is consistent with a door symbol in architectural plans. |  |
| pod-qwen | {"opening_type": "opening"} - The symbol is a simple gap in the wall line with no door or window frame, and the text 'CK3 410/240' indicates a structural element, not an opening for passage. |  |
| session_fable | {"opening_type": "balcony_door"} - The ring marks the glazed element labelled 'CK3 410/240' in the outer wall of the living room, a full-height glazed door onto the tiled terrace outside. |  |
| session_opus | {"opening_type": "balcony_door"} - The glazed sliding unit labelled CK3 410/240 opens from the living room onto the tiled terrace. |  |
| session_sonnet | {"opening_type": "balcony_door"} - A glazed sliding door tagged CK3 410/240 sits in the wall facing the tiled terrace. |  |

### q6-real17-L4-e04116

Image 1:

![q6-real17-L4-e04116](images/real17/q6-real17-L4-e04116.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"opening_type": "opening"} - reader: o_L4_002 opening | wrong |
| pod-agent | {"opening_type": "opening"} - The red ring highlights a gap in the wall between the 'ANTRE' and the 'BANYO WC' that lacks any door leaf, swing arc, or frame, indicating it is a doorless passage. | wrong |
| pod-glm | {"opening_type": "door"} - The red ring marks a rectangular shape with dimensions '50X50' and is located in the wall line between 'BANYO WC' and 'ANTRE' areas, which is typical for a door in a floor plan. | right |
| pod-qwen | {"opening_type": "opening"} - The symbol shows a gap in the wall line with no door or window frame, and the text 'H.B 50X50' indicates a structural element, not an opening for passage. | wrong |
| session_fable | {"opening_type": "door"} - Inside the ring the wall between 'ANTRE' and 'S.ODASI' carries a door symbol with a quarter-circle swing and the label '90/210'. | right |
| session_opus | {"opening_type": "closed_wall"} - The ring marks the "H.B 50X50" shaft, whose wall toward "ANTRE" is drawn solid, with no gap or door swing. | partial |
| session_sonnet | {"opening_type": "door"} - A 90/210 door leaf with a quarter-circle swing arc opens into S.ODASI from ANTRE. | right |

## Q7 stair (5 items)

### q7-real10-L1-714345

Image 1:

![q7-real10-L1-714345](images/real10/q7-real10-L1-714345.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"climbs_toward": "top", "connects": ["1. Normal Kat", "2. Normal Kat"], "stair_kind": "winder"} - reader: f_L1_023 U | wrong |
| pod-agent | {"climbs_toward": "top", "connects": ["1", "17"], "stair_kind": "spiral"} - The drawing shows a circular flight of steps with a central newel post and a curved arrow indicating the direction of ascent, which defines a spiral stair. | wrong |
| pod-glm | {"climbs_toward": "top", "connects": ["asansör"], "stair_kind": "winder"} - The red ring encloses a fan - shaped stair with multiple steps radiating from a central opening, which is characteristic of a winder stair, and the up arrow points toward the top of the drawing. | wrong |
| pod-qwen | {"climbs_toward": "asansör", "connects": ["asansör"], "stair_kind": "winder"} - The stair is marked with a red ring and has a curved, winding shape with numbered steps, indicating a winder stair leading to the elevator. | wrong |
| session_fable | {"climbs_toward": "bottom", "connects": [], "stair_kind": "winder"} - The treads 1 to 17 fan around a half-round well beside 'asansör' with the arrow at tread 17 pointing to the bottom of the drawing toward 'antre'; no storey names are written in the crop. | right |
| session_opus | {"climbs_toward": "bottom", "connects": [], "stair_kind": "winder"} - The treads numbered "1" to "17" fan as winders around a central newel next to the "asansör", the arrow at "17" points to the bottom, and no storey names are written. | right |
| session_sonnet | {"climbs_toward": "top", "connects": ["lower storey", "upper storey"], "stair_kind": "winder"} - Treads numbered 1 to 17 fan around a central well beside 'asansör', with winders at the turns. | wrong |

### q7-real10-L1-c8130e

Image 1:

![q7-real10-L1-c8130e](images/real10/q7-real10-L1-c8130e.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"climbs_toward": "bottom", "connects": ["1. Normal Kat", "2. Normal Kat"], "stair_kind": "winder"} - reader: f_L1_024 U |  |
| pod-agent | {"climbs_toward": "top", "connects": ["zemin", "1. kat"], "stair_kind": "spiral"} - The drawing shows a circular flight of numbered treads (1-18) arranged around a central pole, with an arrow indicating the direction of ascent towards the top of the plan. |  |
| pod-glm | {"climbs_toward": "top", "connects": ["mutfak"], "stair_kind": "winder"} - The red ring encloses a central structure with multiple radial steps, typical of a winder stair, and the drawing shows it within the 'mutfak' (kitchen) area. |  |
| pod-qwen | {"climbs_toward": "asansör", "connects": ["antre", "mutfak"], "stair_kind": "spiral"} - The stair is drawn as a circular, winding path with radial lines and numbered steps, characteristic of a spiral stair, and is located between the 'antre' and 'mutfak' rooms. |  |
| session_fable | {"climbs_toward": "top", "connects": [], "stair_kind": "winder"} - Between the two rooms written 'mutfak' the treads numbered 1 to 16 turn round the central newel with winding treads at the bottom and the arrowhead at tread 16 points to the top of the drawing; no storey names are written. |  |
| session_opus | {"climbs_toward": "top", "connects": [], "stair_kind": "winder"} - Treads 1 to 16 turn half round with fanned winder steps 6 to 10 and no landing, and the arrow at 16 points to the top; no storey names are written. |  |
| session_sonnet | {"climbs_toward": "top", "connects": ["storey below", "storey above"], "stair_kind": "winder"} - A U-shaped stair with fanned winder treads numbered 1 to 16 around a central newel, with the 16 at the top. |  |

### q7-real10-L2-cadf39

Image 1:

![q7-real10-L2-cadf39](images/real10/q7-real10-L2-cadf39.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"climbs_toward": "top", "connects": ["2. Normal Kat", "3. Normal Kat"], "stair_kind": "winder"} - reader: f_L2_023 U | wrong |
| pod-agent | {"climbs_toward": "top", "connects": ["1", "17"], "stair_kind": "spiral"} - The drawing shows a circular flight of steps radiating from a central point, with an up arrow at the top of the flight pointing toward the 'banyo' area, and the treads are numbered sequentially from 1 to 17. | wrong |
| pod-glm | {"climbs_toward": "top", "connects": ["asansör"], "stair_kind": "winder"} - The red ring encloses a fan - shaped stair with multiple steps radiating from a central opening, which is characteristic of a winder stair, and the up arrow points toward the top of the drawing. | wrong |
| pod-qwen | {"climbs_toward": "asansör", "connects": ["asansör"], "stair_kind": "winder"} - The stair is marked with a red ring and has a curved, winding shape with numbered steps, indicating a winder stair leading to the elevator. | wrong |
| session_fable | {"climbs_toward": "bottom (toward antre)", "connects": [], "stair_kind": "winder"} - Treads numbered 1 to 17 fan around a half-round well beside "asansör" and the arrow head sits at tread 17 pointing down toward "antre"; no storey names are written in the crop. | right |
| session_opus | {"climbs_toward": "right", "connects": [], "stair_kind": "winder"} - Radiating winder treads numbered "1" to "17" wrap around a central well, ending at "17" with the arrow mark on the right; no storey names are written. | wrong |
| session_sonnet | {"climbs_toward": "top", "connects": [], "stair_kind": "winder"} - Treads numbered 1-17 radiate around the central newel and no storey names are written. | wrong |

### q7-real19-L0-6707b1

Image 1:

![q7-real19-L0-6707b1](images/real19/q7-real19-L0-6707b1.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"climbs_toward": "top", "connects": ["Zemin Kat", "1. Kat"], "stair_kind": "winder"} - reader: f_L0_006 U | wrong |
| pod-agent | {"climbs_toward": "top", "connects": ["17", "1"], "stair_kind": "winder"} - The drawing shows a fan-shaped arrangement of treads (winders) around a central newel post, with the tread numbers increasing from 1 at the bottom to 17 at the top, indicating the direction of ascent. | wrong |
| pod-glm | {"climbs_toward": "top", "connects": ["not specified in drawing", "not specified in drawing"], "stair_kind": "winder"} - The red ring encloses a stair with multiple steps radiating from a central column, which is characteristic of a winder stair. | wrong |
| pod-qwen | {"climbs_toward": "SAFT", "connects": ["ground", "first"], "stair_kind": "winder"} - The stair has a curved, winding path and is labeled with steps 1 to 17, indicating a multi-step ascent to the SAFT room. | wrong |
| session_fable | {"climbs_toward": "bottom", "connects": [], "stair_kind": "winder"} - The treads 1 to 17 marked '(17X17.5Rh=290/27)' fan around a half-round well with the arrow at tread 17 pointing to the bottom of the drawing next to 'SAFT' and 'ASANSÖR'; no storey names are written in the crop. | right |
| session_opus | {"climbs_toward": "bottom", "connects": [], "stair_kind": "winder"} - The steps numbered "1" to "17" turn around a central newel on radial winder treads, the arrow at "16"/"17" points to the bottom, and no storey names are written at the stair. | right |
| session_sonnet | {"climbs_toward": "top", "connects": ["lower storey", "upper storey"], "stair_kind": "winder"} - Numbered treads 1 to 17 wind around a central well with fan-shaped steps next to 'ASANSÖR' and 'ŞAFT'. | wrong |

### q7-real19-L1-a71e96

Image 1:

![q7-real19-L1-a71e96](images/real19/q7-real19-L1-a71e96.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"climbs_toward": "top", "connects": ["1. Kat", "2. Kat"], "stair_kind": "winder"} - reader: f_L1_004 U |  |
| pod-agent | {"climbs_toward": "top", "connects": ["ZEMİN", "1.KAT"], "stair_kind": "winder"} - The fan-shaped treads (1-8) indicate a winder stair, the up-arrow points toward the top of the drawing, and the label reads '17X17=2890=990/17 (ZEMİN/1.KAT)'. |  |
| pod-glm | {"climbs_toward": "top", "connects": ["not_a_stair", "not_a_stair"], "stair_kind": "winder"} - The red ring marks a stair with multiple steps radiating from a central column, which is characteristic of a winder stair, and the up arrow points toward the top of the drawing. |  |
| pod-qwen | {"climbs_toward": "ANTRE", "connects": ["ASANSOR", "ANTRE"], "stair_kind": "spiral"} - The stair is circular with a central shaft and labeled steps, indicating a spiral design, and the arrow points toward the ANTRE room. |  |
| session_fable | {"climbs_toward": "bottom", "connects": [], "stair_kind": "winder"} - Treads '1' to '17' fan around the central newel marked '115' ('17X17.50Rh=...'), and the arrowhead triangle at treads '16'-'17' points down the drawing next to 'ASANSÖR'; no storey names are written. |  |
| session_opus | {"climbs_toward": "bottom", "connects": [], "stair_kind": "winder"} - Steps numbered 1-17 turn round a central newel on radiating winder treads, and the arrow at steps 16-17 points down; no storey names are written. |  |
| session_sonnet | {"climbs_toward": "bottom", "connects": ["this storey", "next storey up"], "stair_kind": "winder"} - Treads 1 to 17 fan around a central newel with winder steps and an arrow pointing down, text '(17X17.20RH=2.9)'. |  |

## Q8 completion (5 items)

### q8-real11-L-1-8d3153

Image 1:

![q8-real11-L-1-8d3153](images/real11/q8-real11-L-1-8d3153.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"door_steps_onto": "no_door", "under": "terrace_open_to_sky"} - reader: slab outline and doors | right |
| pod-agent | {"door_steps_onto": "no", "under": "terrace_open_to_sky"} - The area is explicitly labeled "TERAS" (Terrace), and the door drawn at its edge opens into the interior room (Yatak Odası) rather than stepping onto the terrace. | wrong |
| pod-glm | {"door_steps_onto": "no", "under": "terrace_open_to_sky"} - The red ring marks an area labeled 'TERAS 5.00M2' which is a terrace, and there is no door drawn at its edge. | wrong |
| pod-qwen | {"door_steps_onto": "yes", "under": "terrace_open_to_sky"} - The area is labeled 'TERAS 5.00M2' and has an open outline, indicating an outdoor floor, and a door symbol is drawn at its edge. | partial |
| session_fable | {"door_steps_onto": "yes", "under": "terrace_open_to_sky"} - The ring marks the area written "TERAS 5.00M2" outside the "YATAK ODASI" wall, drawn with a thin outline and no roof hatch, and the "80/220" door with steps 1-3 at its edge opens onto it. | partial |
| session_opus | {"door_steps_onto": "yes", "under": "terrace_open_to_sky"} - The marked area is the outdoor "TERAS 5.00M2" outside the bedroom, reached by the door at its edge. | partial |
| session_sonnet | {"door_steps_onto": "no_door", "under": "terrace_open_to_sky"} - The ring covers an outline above the room labelled 'TERAS 5.00M2' with no door at its edge. | right |

### q8-real13-L1-d650da

Image 1:

![q8-real13-L1-d650da](images/real13/q8-real13-L1-d650da.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"door_steps_onto": "yes", "under": "nothing_drawn"} - reader: slab outline and doors |  |
| pod-agent | {"door_steps_onto": "no_door", "under": "slab"} - The area inside the red ring is filled with a grid pattern, indicating a built floor (slab), and its boundary is a solid wall line with no door symbol drawn. |  |
| pod-glm | {"door_steps_onto": "yes", "under": "slab"} - The red ring marks a room with a built floor (slab) indicated by grid lines and furniture inside, and a door is drawn at its edge stepping onto this floor. |  |
| pod-qwen | {"door_steps_onto": "no", "under": "nothing_drawn"} - The area under the red ring has no drawn floor or structure, and no door is shown at its edge. |  |
| session_fable | {"door_steps_onto": "yes", "under": "slab"} - The ring marks the small entrance hall inside the apartment between the dining table, the bedroom and the tiled kitchen; it is an indoor floor and the dashed swing of the bedroom door and the entrance door open onto it. |  |
| session_opus | {"door_steps_onto": "yes", "under": "slab"} - The ringed area is the tiled inner hall of the flat, a built floor, and the dashed door swings at its edge open onto that floor. |  |
| session_sonnet | {"door_steps_onto": "yes", "under": "slab"} - The ringed area is a room floor with a dashed door swing at its edge leading into the ceramic-tiled hall, with no void or terrace marking. |  |

### q8-real14-L0-ee5211

Image 1:

![q8-real14-L0-ee5211](images/real14/q8-real14-L0-ee5211.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"door_steps_onto": "no_door", "under": "terrace_open_to_sky"} - reader: slab outline and doors |  |
| pod-agent | {"door_steps_onto": "no_door", "under": "slab"} - The area is filled with a continuous hatching pattern indicating a built floor (slab), and the wall line at its edge is solid with no door symbol drawn. |  |
| pod-glm | {"door_steps_onto": "yes", "under": "slab"} - The red ring marks a patterned area with text like 'Č.W.' and 'M.B.' inside, which is a built floor (slab) in a room, and a door edge is drawn at its bottom with a step onto this floor. |  |
| pod-qwen | {"door_steps_onto": "yes", "under": "slab"} - The area is shown with a floor pattern (diamonds) indicating a slab, and a door symbol is drawn at its edge leading into it. |  |
| session_fable | {"door_steps_onto": "no_door", "under": "terrace_open_to_sky"} - The ring marks the diamond-hatched outdoor floor outside the kitchen corner where only windows 'P3130/150' open onto it, no door. |  |
| session_opus | {"door_steps_onto": "no_door", "under": "terrace_open_to_sky"} - The marked area carries the outdoor tile hatch outside the walls and only a window "P3130/150" and the "H.KOMBI" corner touch it, no door. |  |
| session_sonnet | {"door_steps_onto": "no_door", "under": "terrace_open_to_sky"} - The ringed area is a chevron-hatched terrace outside the walls with only window marks 'P3130/150' at its edge and no door swing drawn. |  |

### q8-real15-L1-93f953

Image 1:

![q8-real15-L1-93f953](images/real15/q8-real15-L1-93f953.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"door_steps_onto": "no_door", "under": "slab"} - reader: slab outline and doors |  |
| pod-agent | {"door_steps_onto": "no_door", "under": "void"} - The area is marked with the text '76B' and is bounded by diagonal lines indicating a stair opening, with no door symbols drawn at its perimeter. |  |
| pod-glm | {"door_steps_onto": "no", "under": "slab"} - The red ring encloses an area with vertical lines and the label '76B', which is a built floor slab, and there is no door drawn at its edge. |  |
| pod-qwen | {"door_steps_onto": "no", "under": "nothing_drawn"} - The area under the red ring has no drawn floor or structure, and no door is shown at its edge. |  |
| session_fable | {"door_steps_onto": "no_door", "under": "slab"} - The ring lies on a hipped roof plane (parallel tile hatching, hip lines and slope arrows, the numbered stair "17x17,65/28" beside it), so a built roof over the storey below and no door is drawn at its edge. |  |
| session_opus | {"door_steps_onto": "no_door", "under": "slab"} - The ring sits on a roof surface drawn with slope hatch lines and filled drainage arrows (dimension "763"), a built slab with no door drawn at its edge. |  |
| session_sonnet | {"door_steps_onto": "no_door", "under": "nothing_drawn"} - The ring sits in the pitched roof hatch with ridge arrows, and no floor or door is drawn there. |  |

### q8-real17-L1-36f2d8

Image 1:

![q8-real17-L1-36f2d8](images/real17/q8-real17-L1-36f2d8.jpg)

_Image 1: a crop of a plan; the red ring marks the place._

| arm | answer | grade |
|---|---|---|
| rules | {"door_steps_onto": "yes", "under": "slab"} - reader: slab outline and doors |  |
| pod-agent | {"door_steps_onto": "yes", "under": "slab"} - The area is labeled 'BANYO' and 'WC' and is drawn with a solid floor and fixtures, while the door symbols at its edges open directly into this space. |  |
| pod-glm | {"door_steps_onto": "no", "under": "slab"} - The red ring marks the ANTRE (entrance hall) area with a built floor (slab) indicated by the grid pattern and room labeling, and no door is drawn at its edge. |  |
| pod-qwen | {"door_steps_onto": "yes", "under": "void"} - The red ring encloses a space labeled 'ANTRE' with dimensions and symbols indicating a void, and a door is drawn at its edge stepping onto the void. |  |
| session_fable | {"door_steps_onto": "yes", "under": "slab"} - The ring covers interior rooms "BANYO a:3.51m2" and "WC a:2.05m2" with tiled floor hatch and the doors tagged "80/210" at their edges step onto that built floor. |  |
| session_opus | {"door_steps_onto": "yes", "under": "slab"} - The ring covers the tiled interior rooms "ANTRE", "WC" and "BANYO" whose "80/210" doors open onto that floor. |  |
| session_sonnet | {"door_steps_onto": "yes", "under": "slab"} - Hatched floor tiles in BANYO, WC and ANTRE with door swings '80/210' at their edges. |  |

## Q9 rooms (5 items)

### q9-real11-L0-083d5c

Image 1:

![q9-real11-L0-083d5c](images/real11/q9-real11-L0-083d5c.jpg)

_Image 1: a crop of a plan; the red mark shows the area._

| arm | answer | grade |
|---|---|---|
| rules | {"room_count": 6, "room_names": ["Banyo", "Cocuk Odası", "Cocuk Odası", "Dus", "Hol", "Yatak Odası"]} - reader: rooms touching the ring | wrong |
| pod-agent | {"room_count": 3, "room_names": ["HOL", "BANYO", "DUS"]} - The red ring encloses the areas labeled "HOL", "BANYO", and "DUS", which are separated by walls and doorways. | wrong |
| pod-glm | {"room_count": 4, "room_names": ["COCUK ODASI", "HOL", "BANYO", "DUS"]} - The red ring encloses areas labeled 'COCUK ODASI' (appearing twice), 'HOL', 'BANYO', and 'DUS' as per the text in the drawing. | wrong |
| pod-qwen | {"room_count": 3, "room_names": ["HOL", "BANYO", "DUS"]} - The red ring encloses the labeled areas for 'HOL', 'BANYO', and 'DUS' as written on the plan. | wrong |
| session_fable | {"room_count": 2, "room_names": ["HOL", "BANYO"]} - The ring encloses the rooms labelled 'HOL 5.80 M2' and 'BANYO 6.20M2' with the wall and the '80/220' door between them; 'DUS 3.00M2' and 'COCUK ODASI' are only cut by the ring edge. | partial |
| session_opus | {"room_count": 1, "room_names": ["HOL"]} - The ring is centred on the corridor labelled "HOL 5.80 M2", and the neighbouring room labels (COCUK ODASI, BANYO) lie outside it. | right |
| session_sonnet | {"room_count": 1, "room_names": ["HOL"]} - The ring is centred on the corridor labelled HOL 5.80 M2 between the two COCUK ODASI and BANYO. | right |

### q9-real13-L3-ccc4ca

Image 1:

![q9-real13-L3-ccc4ca](images/real13/q9-real13-L3-ccc4ca.jpg)

_Image 1: a crop of a plan; the red mark shows the area._

| arm | answer | grade |
|---|---|---|
| rules | {"room_count": 5, "room_names": ["Banyo", "Eb.yatak Odası", "Hidrolik Asansör 4 Kişiliktir", "Hol", "Kat Holü"]} - reader: rooms touching the ring | wrong |
| pod-agent | {"room_count": 2, "room_names": ["BATH", "WC"]} - The text labels "BATH" and "WC" are written inside the two distinct, enclosed spaces within the red ring. | wrong |
| pod-glm | {"room_count": 3, "room_names": ["bathroom", "bedroom", "kitchen"]} - The red ring encloses areas with symbols and labels typical of bathroom (sink, toilet), bedroom (bed shape), and kitchen (stove, counter) features, and the text 'MER: 16(16.87x/25)' and 'MER: 15(20x/25)' near these areas indicate distinct room types. | right |
| pod-qwen | {"room_count": 1, "room_names": ["Kitchen"]} - The area is labeled with 'MER: 16(16.87x/25)' and 'MER: 15(20x/25)', which are standard abbreviations for kitchen equipment layout in architectural plans. | wrong |
| session_fable | {"room_count": 3, "room_names": []} - Inside the ring the drawing shows a bathroom with shower tray, basin and WC, the small entrance hall below it with dashed door swings, and the enclosed shaft room on the other side of the thick section line 'A'; none of them carries a written name. | right |
| session_opus | {"room_count": 3, "room_names": []} - The ring covers a wardrobe niche, a bathroom with WC, basin and shower tray, and a lift shaft between hatched walls, with no room names written inside it. | right |
| session_sonnet | {"room_count": 4, "room_names": []} - The ringed area holds a bedroom with a bed, a stair, a bathroom and a WC, none of which has a written room name in the crop. | partial |

### q9-real14-L4-e2b710

Image 1:

![q9-real14-L4-e2b710](images/real14/q9-real14-L4-e2b710.jpg)

_Image 1: a crop of a plan; the red mark shows the area._

| arm | answer | grade |
|---|---|---|
| rules | {"room_count": 12, "room_names": ["Banyo", "Banyo", "Depo", "Depo", "E.yat.od.", "E.yat.od.", "Elek.şoh. Asansör", "Hava Bacası", "Koridor", "WC", "Y.banyo Elek.şoh.", "Y.banyo Elek.şoh."]} - reader: rooms touching the ring |  |
| pod-agent | {"room_count": 3, "room_names": ["WC", "WC", "H.B"]} - The drawing explicitly labels two separate rooms as "WC" and one room as "H.B" within the marked area. |  |
| pod-glm | {"room_count": 4, "room_names": ["BOSCHET", "ELEKSOH", "ELEKSOH"]} - The red ring area contains four distinct sections labeled with names like 'BOSCHET' and 'ELEKSOH'. |  |
| pod-qwen | {"room_count": 3, "room_names": ["Bath", "Toilet", "Washbasin"]} - The symbols and labels 'Bath', 'Toilet', and 'Washbasin' are drawn within the red ring. |  |
| session_fable | {"room_count": 6, "room_names": []} - The ring holds six separate wet rooms, each with its own door tagged "K180/210" and only fixture texts ("ELEK.ŞOH", "B 50X50", "H.B 50X50") around the central shaft, no room name is written. |  |
| session_opus | {"room_count": 6, "room_names": []} - Six small wet rooms (two with shower and "ELEK SOH", two with WC and shower behind "K180/210" doors, two with squat toilets) surround a hatched shaft, and none has a written room name. |  |
| session_sonnet | {"room_count": 6, "room_names": []} - Two shower cubicles, two bathrooms with hatched floor and two WC cells are drawn with no room names, only door tags like K180/210. |  |

### q9-real15-L1-748b98

Image 1:

![q9-real15-L1-748b98](images/real15/q9-real15-L1-748b98.jpg)

_Image 1: a crop of a plan; the red mark shows the area._

| arm | answer | grade |
|---|---|---|
| rules | {"room_count": 4, "room_names": ["Banyo", "Koridor", "Yatak Od.", "Yatak Od."]} - reader: rooms touching the ring |  |
| pod-agent | {"room_count": 1, "room_names": ["CK3 200/220"]} - The area enclosed by the red ring contains a single room labeled with the text "CK3 200/220". |  |
| pod-glm | {"room_count": 2, "room_names": ["bedroom", "bathroom"]} - The red ring encloses a large rectangular area with a bed symbol and a smaller adjacent area with a toilet and sink symbol, labeled as bedroom and bathroom respectively. |  |
| pod-qwen | {"room_count": 2, "room_names": ["Kitchen", "Dining Room"]} - The drawing shows a kitchen with a sink and stove, and a dining room with a table and chairs, as indicated by the furniture symbols and layout. |  |
| session_fable | {"room_count": 2, "room_names": []} - The ring covers an unnamed bedroom (bed symbol) and the tiled balcony above it reached through the window 'OK3 200/220'; no room name text is written inside the ring. |  |
| session_opus | {"room_count": 2, "room_names": []} - The ring holds an unlabelled tiled balcony behind the glazed door "CK3 200/220" and part of the bedroom with its bed; neither carries a written name. |  |
| session_sonnet | {"room_count": 2, "room_names": []} - The ring holds a tiled balcony-like area and the bedroom with a bed below it, with no room text written inside the ring. |  |

### q9-real17-L0-f40a70

Image 1:

![q9-real17-L0-f40a70](images/real17/q9-real17-L0-f40a70.jpg)

_Image 1: a crop of a plan; the red mark shows the area._

| arm | answer | grade |
|---|---|---|
| rules | {"room_count": 2, "room_names": ["Dükkan", "Dükkan"]} - reader: rooms touching the ring |  |
| pod-agent | {"room_count": 1, "room_names": ["DÜKKAN"]} - The area contains a single enclosed space labeled "DÜKKAN" with an entrance marked "DÜKKAN GİRİŞİ". |  |
| pod-glm | {"room_count": 3, "room_names": ["1", "2", "3"]} - The drawing inside the red ring shows three labeled rooms named 1, 2, 3, as indicated by the text labels next to the room divisions. |  |
| pod-qwen | {"room_count": 1, "room_names": ["DÜKKAN"]} - The text 'DÜKKAN' is written inside the red circle, indicating it is the name of the room. |  |
| session_fable | {"room_count": 1, "room_names": ["DÜKKAN GİRİŞİ"]} - The ring sits on the shop entrance landing with steps '1 2 3' and the label 'DÜKKAN GİRİŞİ' at the street 'HALİL FAHRİ ORMAN CAD.NO:101'; the shop interiors ('DÜKKAN a:65.56m2') lie mostly outside the ring. |  |
| session_opus | {"room_count": 1, "room_names": ["DÜKKAN GİRİŞİ"]} - The ring holds only the shop entrance labelled "DÜKKAN GİRİŞİ" with its three steps "(3X17.64Rh=56/27)" and door "100/210"; "DÜKKAN" is outside the ring. |  |
| session_sonnet | {"room_count": 1, "room_names": ["DÜKKAN GİRİŞİ"]} - The ring holds the shop entrance landing with steps 1 2 3 labelled DÜKKAN GİRİŞİ. |  |

