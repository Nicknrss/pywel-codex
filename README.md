# Pywel Codex

**Companion 100% para Crimson Desert.** Lê o seu save automaticamente, mostra onde você está num mapa ao vivo e monta um guia personalizado só com o que falta: missões passo a passo, facções, desafios, diário/coletáveis e as 41 conquistas da Steam.

> Inspirado no [Hyrule Tracker](https://github.com/jv-prado/hyrule-tracker), com o visual do VIceStation. Projeto de fã, sem afiliação com a Pearl Abyss.

## O que ele faz

- **Lê o save sozinho.** Detecta o save mais recente em `%LOCALAPPDATA%\Pearl Abyss\CD\save`, decodifica e acompanha as mudanças a cada salvamento (ou escolha um slot fixo). Nada de marcar item por item.
- **Mapa ao vivo.** O mapa é renderizado a partir das camadas do próprio jogo (terra, relevo, estradas, rios). Seu personagem aparece com a direção para onde olha, e o mapa segue você. Camadas: locais (conhecidos e não descobertos), missões pendentes, objetivos ativos, pontos descobertos e Portões do Abismo.
- **“Perto de você”.** Lista os objetivos ativos e os locais mais próximos, com a distância.
- **Guia 100% personalizado.**
  - *Roteiro*: ordem recomendada e o que é perdível.
  - *História*: capítulos com as missões que faltam.
  - *Facções*: todas as facções do jogo (Família Celeste, Jubas Cinzentas, Serkis…) com as missões restantes e dicas de ordem.
  - *Desafios*: cada categoria (Labirinto, Pináculos, Constelações, Abismo, maestrias…) com cada desafio que falta.
  - *Diário*: personagens, criaturas, chefes, coletáveis, colecionáveis e mais, com o que você já aprendeu.
- **Missões passo a passo.** Cada missão abre com os objetivos e subetapas, os textos oficiais do jogo, o que já foi feito marcado e um botão para ver no mapa.
- **Conquistas.** As 41 conquistas da Steam, com o estado real da sua conta, o progresso medido pelo save, um guia de como conseguir e avisos de perdíveis.
- **Overlay.** Uma janela compacta, sempre por cima, com minimapa e o que há por perto.
- **No celular.** Ative “Acesso pela rede local” e abra o endereço mostrado em Configurações.
- **Multi-idioma.** Os textos de missões e locais vêm do próprio jogo, em 15 idiomas.

## Segurança

O Pywel Codex **só lê** arquivos. Nunca altera o jogo nem os saves. Nenhum conteúdo do jogo é distribuído com o app: os textos, as missões e o mapa são extraídos na hora, da sua própria instalação, e ficam em cache em `%LOCALAPPDATA%\PywelCodex`.

## Como usar

### Pelo executável
Baixe a release, extraia e abra `PywelCodex.exe`. Na primeira execução ele lê os dados do jogo e gera o mapa (menos de um minuto).

### Pelo código-fonte (Python 3.11+)
```bat
git clone https://github.com/Nicknrss/pywel-codex
cd pywel-codex
"Pywel Codex.bat"
```
Ou manualmente:
```bat
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m pywel_codex            :: janela própria (WebView2)
.venv\Scripts\python -m pywel_codex --browser  :: no navegador padrão
.venv\Scripts\python -m pywel_codex --server   :: só o servidor (para outro dispositivo)
```

### Gerar o .exe
```powershell
.\build.ps1
```

## Como funciona

| Parte | Arquivo |
|---|---|
| Leitura dos pacotes `.pamt/.paz` (ChaCha20 + LZ4) | `pywel_codex/gamefs/` |
| Tabelas estáticas e textos `.paloc` | `pywel_codex/gamefs/tables.py` |
| Catálogo (missões, objetivos, facções, diário, locais) | `pywel_codex/data/extract.py` |
| Save: descriptografia, LZ4 e o formato refletido | `pywel_codex/save/reader.py` |
| Progresso do jogador | `pywel_codex/save/progress.py` |
| Regras de 100% e conquistas | `pywel_codex/compute.py` |
| Conquistas e estado da Steam | `pywel_codex/steam.py` |
| Mapa (camadas SDF do jogo → blocos) | `pywel_codex/mapgen.py` |
| Servidor local + eventos ao vivo | `pywel_codex/server.py` |
| Interface | `pywel_codex/web/` |
| Guias escritos (conquistas, roteiro, facções) | `pywel_codex/guides/` |

## Testes
```bat
.venv\Scripts\python -m pytest
```

## Licença
MIT. Veja [LICENSE](LICENSE) e [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Crimson Desert é marca da Pearl Abyss.
