#!/usr/bin/env python3
"""Gera assets/print.png e assets/demo.gif (820x460) com PIL.

Cena: mesa de despacho de madeira com três papéis e a almofada de
tinta; o carimbo APROVADO desce sobre o papel do meio e deixa a
marca — é o elemento animado. Dados reais da demo (5 pedidos,
1 aprovado, 1 recusado, 1 vencido/escalonado, cadeia válida).
"""
import os

from PIL import Image, ImageDraw, ImageFont

RAIZ = os.path.join(os.path.dirname(__file__), "..")
L, A = 820, 460


def fonte(tamanho, negrito=False):
    nomes = ["DejaVuSerif-Bold.ttf" if negrito else "DejaVuSerif.ttf",
             "DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf"]
    for nome in nomes:
        caminho = "/usr/share/fonts/truetype/dejavu/" + nome
        if os.path.exists(caminho):
            return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default()


PAPEIS = [(60, 150, "Notebook p/ equipe", "Financeiro 2/2", "APROVADO", (46, 125, 79)),
          (300, 168, "Contrato predial", "Jurídico 1/2 · VENCIDO", None, (176, 58, 46)),
          (540, 150, "Cadeira gamer", "Gestor direto", "RECUSADO", (176, 58, 46))]


def cena(t):
    """t em 0..1: descida do carimbo sobre o papel do meio."""
    img = Image.new("RGB", (L, A), (138, 90, 51))
    dr = ImageDraw.Draw(img)
    for x in range(0, L, 122):  # tábuas da mesa
        dr.line([(x, 0), (x, A)], fill=(110, 69, 38), width=4)
    dr.text((26, 18), "ARA 642 — Aprovador de Fluxos", font=fonte(27, True),
            fill=(253, 243, 218))
    dr.text((26, 54), "5 pedidos · 1 aprovado · 1 recusado · 1 vencido/escalonado · "
            "trilha de auditoria válida", font=fonte(15), fill=(240, 221, 186))
    # almofada de tinta
    dr.rounded_rectangle([620, 84, 786, 128], 8, fill=(43, 43, 51),
                         outline=(23, 23, 28), width=4)
    dr.text((703, 97), "ALMOFADA DE TINTA", font=fonte(12, True),
            fill=(207, 210, 224), anchor="ma")
    # papéis
    for x, y, titulo, etapa, selo, cor in PAPEIS:
        dr.rounded_rectangle([x, y, x + 220, y + 190], 3, fill=(255, 253, 244),
                             outline=(201, 180, 138), width=2)
        dr.text((x + 14, y + 12), titulo, font=fonte(15, True), fill=(58, 46, 34))
        dr.text((x + 14, y + 38), etapa, font=fonte(13), fill=(122, 106, 83))
        for i in range(3):
            dr.line([(x + 14, y + 74 + i * 22), (x + 206, y + 74 + i * 22)],
                    fill=(201, 180, 138), width=1)
        if selo:
            dr.rounded_rectangle([x + 34, y + 128, x + 196, y + 168], 6,
                                 outline=cor, width=4)
            dr.text((x + 115, y + 137), selo, font=fonte(19, True), fill=cor,
                    anchor="ma")
    # carimbo descendo sobre o papel do meio; marca aparece no fim
    cx, cy = 410, int(96 + 196 * t)
    if t > 0.82:
        dr.rounded_rectangle([344, 296, 496, 338], 6, outline=(46, 125, 79), width=4)
        dr.text((420, 305), "APROVADO", font=fonte(19, True), fill=(46, 125, 79),
                anchor="ma")
    dr.rounded_rectangle([cx - 22, cy - 58, cx + 22, cy - 14], 18,
                         fill=(176, 122, 69), outline=(93, 59, 24), width=3)
    dr.rounded_rectangle([cx - 66, cy - 14, cx + 66, cy + 16], 4,
                         fill=(239, 227, 194), outline=(46, 125, 79), width=4)
    dr.text((cx, cy - 8), "APROVADO", font=fonte(15, True), fill=(46, 125, 79),
            anchor="ma")
    dr.text((26, 426), "127.0.0.1:6420 · nada sai da máquina", font=fonte(14),
            fill=(240, 221, 186))
    return img


def main():
    os.makedirs(os.path.join(RAIZ, "assets"), exist_ok=True)
    cena(1.0).save(os.path.join(RAIZ, "assets", "print.png"))
    quadros = [cena(i / 11) for i in range(12)]
    quadros[0].save(os.path.join(RAIZ, "assets", "demo.gif"), save_all=True,
                    append_images=quadros[1:], duration=140, loop=0)
    print("print.png e demo.gif gerados (820x460, 12 quadros)")


if __name__ == "__main__":
    main()
