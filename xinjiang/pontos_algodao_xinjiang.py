"""Pontos de temperatura nas regiões algodoeiras de Xinjiang: testes de acesso e índice do Step 1.

Coordenadas da sede de cada prefeitura, tiradas do geocoding do Open-Meteo (base GeoNames) em 24/11/2026;
o id GeoNames vai junto para dar para conferir. No Step 1 (aprovado em 25/11/2026) a região é a média simples
dos seus 3 pontos, sem pesos; Changji (14% dos pixels da máscara GDA) não tem ponto próprio, e Shihezi fica ao
lado. Pesos por prefeitura seguem em aberto no README do módulo (xinjiang/README.md).

Desde 01/12/2026 (aprovado pelo Rocco) a série de cada ponto é a média das células ERA5-Land de planície em
volta da cidade, não a célula da coordenada: a célula de Wusu tem altitude média de 611 m (pega o sopé do
Tianshan) contra 474 m da cidade, e saía 2 °C mais fria em jul-ago que as células de planície ao lado.
"""

# (região, prefeitura, cidade, latitude, longitude, id GeoNames)
PONTOS_ALGODAO_XINJIANG = [
    ("South (Tarim)", "Aksu", "Aksu", 41.18418, 80.27921, 1529660),
    ("South (Tarim)", "Kashgar", "Kashgar", 39.46718, 75.98675, 1280849),
    ("South (Tarim)", "Bayingolin", "Korla", 41.76055, 86.15231, 1529376),
    ("North (Junggar)", "Shihezi", "Shihezi", 44.30230, 86.03694, 1529195),
    ("North (Junggar)", "Tacheng", "Wusu", 44.43105, 84.67623, 1529099),
    ("North (Junggar)", "Bortala", "Bole", 44.89334, 82.06993, 8521718),
]

# Regra das células de planície: centro da célula ERA5-Land (grade de 0,1°) a até RAIO_CELULAS_KM da cidade e
# altitude média da célula a até TOLERANCIA_ALTITUDE_M da altitude da cidade.
RAIO_CELULAS_KM = 15
TOLERANCIA_ALTITUDE_M = 100  # ±150 m deixava entrar o sopé em Wusu e Bole (proposta de 01/12/2026, README)

# Altitude da cidade: GeoNames (mesmo id da lista acima), conferida em 24/11/2026.
ALTITUDE_CIDADE_M = {"Aksu": 1119, "Kashgar": 1284, "Korla": 945, "Shihezi": 467, "Wusu": 474, "Bole": 509}

# Todas as células com centro a até 15 km de cada cidade: (latitude, longitude, altitude média da célula em m).
# Altitude média = `elevation` que o Open-Meteo devolve com `elevation=nan` e models=era5_land (sem correção
# de relevo), consultada em 01/12/2026. Lista fixa: a grade do ERA5-Land não muda, e assim o script de
# atualização não gasta pedido para descobrir a altitude.
CELULAS_ERA5_LAND_ATE_15_KM = {
    "Aksu": [(41.1, 80.2, 1149), (41.1, 80.3, 1110), (41.1, 80.4, 1103), (41.2, 80.2, 1106), (41.2, 80.3, 1107),
             (41.2, 80.4, 1130), (41.3, 80.2, 1151), (41.3, 80.3, 1155)],
    "Kashgar": [(39.4, 75.9, 1311), (39.4, 76.0, 1269), (39.4, 76.1, 1243), (39.5, 75.9, 1381), (39.5, 76.0, 1320),
                (39.5, 76.1, 1278), (39.6, 76.0, 1430)],
    "Korla": [(41.7, 86.0, 851), (41.7, 86.1, 880), (41.7, 86.2, 964), (41.7, 86.3, 1066), (41.8, 86.0, 987),
              (41.8, 86.1, 1023), (41.8, 86.2, 1064), (41.8, 86.3, 1087)],
    "Shihezi": [(44.2, 86.0, 703), (44.2, 86.1, 703), (44.3, 85.9, 484), (44.3, 86.0, 488), (44.3, 86.1, 485),
                (44.3, 86.2, 475), (44.4, 86.0, 407), (44.4, 86.1, 409)],
    "Wusu": [(44.3, 84.7, 782), (44.4, 84.5, 586), (44.4, 84.6, 599), (44.4, 84.7, 611), (44.4, 84.8, 613),
             (44.5, 84.6, 444), (44.5, 84.7, 448), (44.5, 84.8, 443)],
    "Bole": [(44.8, 82.0, 639), (44.8, 82.1, 471), (44.8, 82.2, 358), (44.9, 81.9, 761), (44.9, 82.0, 613),
             (44.9, 82.1, 487), (44.9, 82.2, 412), (45.0, 82.0, 655), (45.0, 82.1, 579)],
}


def celulas_planicie(cidade: str) -> list[tuple[float, float]]:
    """(latitude, longitude) das células que entram na média do ponto."""
    altitude = ALTITUDE_CIDADE_M[cidade]
    return [(latitude, longitude) for latitude, longitude, altitude_celula in CELULAS_ERA5_LAND_ATE_15_KM[cidade]
            if abs(altitude_celula - altitude) <= TOLERANCIA_ALTITUDE_M]
