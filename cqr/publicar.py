"""Publicação da lista na pasta da rede, guardando a anterior em versoes/."""
import pathlib

from .comum import LISTA, gravar_atomico, gravar_json, ler_json


class Conflito(Exception):
    pass


def publicar(pasta, nova, rev_base):
    """rev_base: revisão que estava publicada quando a edição começou (None se a pasta não tinha lista)."""
    pasta = pathlib.Path(pasta)
    atual_txt = None
    try:
        atual_txt = (pasta / LISTA).read_text(encoding="utf-8")
    except FileNotFoundError:
        pass
    atual = ler_json(pasta / LISTA) if atual_txt is not None else None
    rev_atual = atual.get("rev") if atual else None
    if rev_atual != rev_base:
        raise Conflito(f"A pasta tem a rev. {rev_atual}, e a edição partiu da rev. {rev_base}. "
                       "Recarregue a lista e refaça a alteração para não perder o que mudou.")
    if atual_txt is not None:
        gravar_atomico(pasta / "versoes" / f"lista rev{rev_atual}.json", atual_txt)
    gravar_json(pasta / LISTA, nova)
    return nova["rev"]
