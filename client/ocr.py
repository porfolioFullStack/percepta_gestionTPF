"""
OCR especializado en patentes argentinas.

Formatos:
  - Viejo:    LLL NNN  (3L+3D)   ej: NVZ 087
  - Mercosur: LL NNN LL (2L+3D+2L) ej: AB 123 CD

Pipeline:
  1. Detectar formato por franja azul (HSV)
  2. Recortar según formato (Mercosur: trim 28%, viejo: trim mínimo)
  3. 6 variantes de preprocesamiento
  4. EasyOCR con allowlist en cada variante
  5. Agrupar candidatos por largo y votar carácter a carácter
  6. Corrección posicional (L/D) sobre el resultado votado
  7. Validar score >= 0.70
"""
import re
import threading
from collections import Counter

import cv2
import numpy as np

# ── Tablas de corrección posicional ──────────────────────────────────────────
_DIG_A_LET = {'0': 'O', '1': 'I', '2': 'Z', '5': 'S', '6': 'G', '8': 'B'}
_LET_A_DIG = {
    'O': '0', 'D': '0', 'Q': '0', 'C': '0',
    'I': '1', 'L': '1',
    'Z': '2',
    'S': '5',
    'G': '6',
    'B': '8',
}

_PATRONES = [
    ('LLLDDD',  'viejo'),
    ('LLDDDLL', 'mercosur'),
]

# ── EasyOCR — lazy singleton thread-safe ─────────────────────────────────────
_reader     = None
_reader_lck = threading.Lock()

def _get_reader():
    global _reader
    with _reader_lck:
        if _reader is None:
            import easyocr
            _reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _reader


# ── Detección de formato ──────────────────────────────────────────────────────

def _es_mercosur(bgr: np.ndarray) -> bool:
    """True si la franja superior tiene dominancia azul (banda Mercosur)."""
    h = bgr.shape[0]
    franja = bgr[0: max(1, int(h * 0.28)), :]
    hsv    = cv2.cvtColor(franja, cv2.COLOR_BGR2HSV)
    mask   = cv2.inRange(hsv, (90, 40, 40), (135, 255, 255))
    ratio  = (mask > 0).sum() / max(1, mask.size)
    return ratio > 0.12


# ── Recorte según formato ─────────────────────────────────────────────────────

def _recortar(bgr: np.ndarray, mercosur: bool) -> np.ndarray:
    h = bgr.shape[0]
    if mercosur:
        # Eliminar franja azul superior y borde inferior
        return bgr[int(h * 0.28): int(h * 0.88), :]
    else:
        # Viejo: recortar header "REPUBLICA ARGENTINA" superior y borde inferior
        return bgr[int(h * 0.18): int(h * 0.92), :]


# ── Preprocesamiento ──────────────────────────────────────────────────────────

def _preproc(bgr: np.ndarray, variante: str) -> np.ndarray:
    nh, nw = bgr.shape[:2]
    if nh < 4 or nw < 4:
        return bgr
    bgr  = cv2.resize(bgr, (int(nw * 2.5), int(nh * 2.5)),
                      interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    if variante == 'gray':
        th = gray
    elif variante == 'otsu':
        _, th = cv2.threshold(gray, 0, 255,
                              cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    elif variante == 'otsu_inv':
        _, th = cv2.threshold(gray, 0, 255,
                              cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    elif variante == 'clahe':
        eq  = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
        _, th = cv2.threshold(eq, 0, 255,
                              cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    elif variante == 'adaptive':
        th = cv2.adaptiveThreshold(gray, 255,
                                   cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY, 15, 4)
    elif variante == 'sharpen':
        kernel = np.array([[-1,-1,-1],[-1, 9,-1],[-1,-1,-1]])
        sh     = cv2.filter2D(gray, -1, kernel)
        _, th  = cv2.threshold(sh, 0, 255,
                               cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    else:
        th = gray

    return cv2.cvtColor(th, cv2.COLOR_GRAY2BGR)


# ── Motor OCR ─────────────────────────────────────────────────────────────────

def _ocr_raw(img: np.ndarray) -> str:
    results = _get_reader().readtext(
        img, detail=0, paragraph=False,
        allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ",
    )
    return re.sub(r'[^A-Z0-9]', '', ''.join(results).upper())


def _score_patron(texto: str, patron: str) -> float:
    if len(texto) != len(patron):
        return 0.0
    hits = sum(
        1 for c, p in zip(texto, patron)
        if (p == 'L' and (c.isalpha() or c in _DIG_A_LET))
        or (p == 'D' and (c.isdigit() or c in _LET_A_DIG))
    )
    return hits / len(patron)


def _corregir(texto: str, patron: str) -> str:
    if len(texto) != len(patron):
        return texto
    out = []
    for c, p in zip(texto, patron):
        if p == 'L' and c.isdigit():
            c = _DIG_A_LET.get(c, c)
        elif p == 'D' and c.isalpha():
            c = _LET_A_DIG.get(c, c)
        out.append(c)
    return ''.join(out)


def _es_valido_formato(texto: str, patron: str) -> bool:
    """Tras corrección, todo D debe ser dígito y todo L debe ser letra."""
    if len(texto) != len(patron):
        return False
    for c, p in zip(texto, patron):
        if p == 'D' and not c.isdigit():
            return False
        if p == 'L' and not c.isalpha():
            return False
    return True


def _formatear(texto: str, tipo: str) -> str:
    if tipo == 'viejo':
        return f"{texto[:3]} {texto[3:]}"
    if tipo == 'mercosur':
        return f"{texto[:2]} {texto[2:5]} {texto[5:]}"
    return texto


def _extraer_candidatos(raw: str, mercosur: bool) -> list[tuple[str, str, float]]:
    """Extrae substrings del largo correcto según formato detectado."""
    # Si detectamos Mercosur por color, solo buscamos largo 7. Y viceversa.
    patrones = [p for p in _PATRONES if (p[1] == 'mercosur') == mercosur]
    cands = []
    for patron, tipo in patrones:
        largo = len(patron)
        for i in range(max(1, len(raw) - largo + 1)):
            sub = raw[i: i + largo]
            if len(sub) != largo:
                continue
            score = _score_patron(sub, patron)
            cands.append((sub, tipo, score))
    return cands


# ── Votación a nivel de carácter ──────────────────────────────────────────────

def _votar(lecturas: list[str], largo: int) -> str:
    """Para cada posición vota el carácter más frecuente entre todas las lecturas."""
    posiciones = [[] for _ in range(largo)]
    for s in lecturas:
        if len(s) == largo:
            for i, c in enumerate(s):
                posiciones[i].append(c)
    return ''.join(
        Counter(chars).most_common(1)[0][0] if chars else '?'
        for chars in posiciones
    )


# ── Función principal ─────────────────────────────────────────────────────────

def _intentar_formato(crops: list, mercosur: bool) -> tuple[str, float]:
    """
    Corre OCR sobre todos los crops buscando el formato indicado.
    Devuelve (texto, score_mejor) o ("---", 0.0) si no hay candidato válido.
    """
    variantes = ['gray', 'otsu', 'otsu_inv', 'clahe', 'adaptive', 'sharpen']
    por_tipo: dict[tuple, list[str]] = {}

    for crop in crops:
        recorte = _recortar(crop, mercosur)
        for v in variantes:
            try:
                img = _preproc(recorte, v)
                raw = _ocr_raw(img)
                for sub, tipo, score in _extraer_candidatos(raw, mercosur):
                    if score < 0.70:
                        continue
                    por_tipo.setdefault((len(sub), tipo), []).append(sub)
            except Exception:
                continue

    mejores = []
    for (largo, tipo), lecturas in por_tipo.items():
        patron    = next(p for p, t in _PATRONES if t == tipo)
        votado    = _votar(lecturas, largo)
        corregido = _corregir(votado, patron)
        score     = _score_patron(corregido, patron)
        if score >= 0.70 and _es_valido_formato(corregido, patron):
            mejores.append((_formatear(corregido, tipo), score, len(lecturas)))

    if not mejores:
        return "---", 0.0
    mejor = max(mejores, key=lambda x: (x[1], x[2]))
    return mejor[0], mejor[1]


def detectar_patente_multi(crops: list) -> str:
    """
    OCR con votación entre múltiples frames del mismo bbox.
    Cada crop es una imagen BGR del recorte de patente.
    Retorna '---' si ninguno produce lectura confiable.
    """
    if not crops:
        return "---"
    mercosur     = _es_mercosur(crops[0])
    texto, score = _intentar_formato(crops, mercosur)
    if texto == "---":
        texto, score = _intentar_formato(crops, not mercosur)
    return texto


def detectar_patente(crop_bgr: np.ndarray) -> str:
    """Wrapper de un solo frame. Usa detectar_patente_multi internamente."""
    return detectar_patente_multi([crop_bgr])


def normalizar(texto: str) -> str:
    return re.sub(r'[^A-Z0-9]', '', texto.upper())


def levenshtein(a: str, b: str) -> int:
    """Distancia de edición mínima entre dos strings."""
    a, b = normalizar(a), normalizar(b)
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    dp = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, dp[0] = dp[0], i
        for j, cb in enumerate(b, 1):
            prev, dp[j] = dp[j], min(dp[j] + 1, dp[j-1] + 1, prev + (ca != cb))
    return dp[len(b)]


def es_match(ocr_texto: str, autorizada: str, tolerancia: int = 1) -> bool:
    """
    True si la patente leída coincide con la autorizada dentro de la tolerancia.
    tolerancia=1 absorbe confusiones típicas D/B, C/G, 0/O, etc.
    """
    if not ocr_texto or not autorizada:
        return False
    return levenshtein(ocr_texto, autorizada) <= tolerancia
