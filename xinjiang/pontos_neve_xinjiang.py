"""Pontos de neve nas cabeceiras dos rios que irrigam o algodão de Xinjiang (demanda 1, Step 3).

Cada ponto é o centro de uma célula ERA5-Land (0,1°) no curso superior do rio, acima de ~2.300 m no leito; a
altitude média da célula fica entre 2.600 e 3.700 m. Curso do rio: OpenStreetMap (Overpass, 07/12/2026); lugares:
GeoNames pelo geocoding do Open-Meteo. Escolha dos 9 pontos e ligações rio → prefeitura: decisões provisórias do
Claude (revisar), em xinjiang/AGUA.md (2 e 7).

Três pontos ficam no Quirguistão (Sary-Jaz, Ak-Say, Kyzyl-Suu): a água nasce lá e desce para os oásis de Aksu e
Kashgar. Nenhuma célula é de geleira: o mínimo de agosto foi 0,00 m em todas, 2018-2025 (teste de 07/12/2026).
"""

# (região, rio na tela, prefeituras irrigadas na tela, local, latitude, longitude, de onde veio o ponto)
PONTOS_NEVE_XINJIANG = [
    ("South (Tarim)", "Kaidu", "Bayingolin (Korla, via Lake Bosten)", "Bayanbulak", 43.0, 84.1,
     "GeoNames 1529608 (Bayanbulak); OSM relation 19283679 (Kaidu)"),
    ("South (Tarim)", "Aksu (Sary-Jaz)", "Aksu", "Sary-Jaz valley, Kyrgyzstan", 42.2, 79.1,
     "OSM way 76596167 (Saryjaz, bed ~2,640 m)"),
    ("South (Tarim)", "Aksu (Toxkan)", "Aksu", "Ak-Say valley, Kyrgyzstan", 40.9, 76.4,
     "OSM way 27375016 (Ak-Say, 托什干河, bed ~3,090 m)"),
    ("South (Tarim)", "Kaxgar (Kyzyl-Suu)", "Kashgar", "Irkeshtam, Kyrgyzstan", 39.7, 73.9,
     "GeoNames 1222663 (Irkeshtam); OSM way 169089272 (Kyzylsu)"),
    ("South (Tarim)", "Yarkant (Taxkorgan)", "Kashgar (Yarkant, Makit, Bachu)", "Tashkurgan", 37.8, 75.2,
     "GeoNames 1279901 (Tashkurgan); OSM way 977746784 (Tashkurgan River)"),
    ("North (Junggar)", "Manas", "Shihezi", "upper Manas", 43.5, 85.6,
     "OSM relation 19748317 (Manas River, bed ~2,360 m)"),
    ("North (Junggar)", "Kuytun", "Tacheng (Wusu)", "upper Kuytun", 43.8, 84.7,
     "OSM way 948966065 (Kuytun River, bed ~2,335 m)"),
    ("North (Junggar)", "Bortala", "Bortala (Bole)", "upper Bortala", 44.9, 80.1,
     "OSM ways 570663379/570663377 (Bortala River, bed ~2,480 m)"),
    ("North (Junggar)", "Jing", "Bortala (Jinghe)", "upper Jing", 44.1, 83.3,
     "OSM way 399360709 (Jing River, bed ~2,540 m)"),
]
