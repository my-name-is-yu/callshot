# callshot

未解決の数学の問題を、**確かめる前に予測を書く**ことで進めるためのスキルです。
名前は、打つ前に狙いを宣言するコールショットから取りました。

AI に研究課題を任せると、結果が出た後で「予想どおりでした」という報告が返ってきがちです。
callshot は、一手ごとに、仮説と、真の場合・偽の場合に何が見えるかを先に書かせます。
予測は後から書き換えられないので、外れたときに外れたと分かり、そこから次の問いを立てられます。

## できること

- 問いと「決着の形」を先に決め、問いの木として保つ
- 一手ごとに、予測・結果・札（確定／反証／未決／打ち切り）・検証の水準を記録する
- 主張の一覧を、機械検証・再現可能な計算・文章の証明のみ、の水準つきで書き出す
- 方針を考えるエージェントと、計算や証明を進めるエージェントの間の、依頼・報告・査読の型を提供する

## 入れ方

このリポジトリを取得し、`skills/callshot/` を次の場所にコピーするか、リンクを作ります。リンクにしておくと、リポジトリを更新するだけで両方に反映されます。

| 環境 | 場所 |
|---|---|
| Claude Code | `~/.claude/skills/callshot/`、またはリポジトリの `.claude/skills/callshot/` |
| Codex CLI | `~/.agents/skills/callshot/`、またはリポジトリの `.agents/skills/callshot/` |

Python 3.9 以降の標準ライブラリだけで動きます。

```sh
ln -s "$PWD/skills/callshot" ~/.agents/skills/callshot
ln -s "$PWD/skills/callshot" ~/.claude/skills/callshot
```

記録係の試験は `python3 -m unittest discover -s tests` で実行できます。

## 使い方

「callshot で進めて」と頼むと、エージェントは問いと決着の形を書き、地図を作ってから、一手ずつ進めます。
記録は課題のリポジトリの `callshot/` に置かれます。

```sh
python3 skills/callshot/scripts/callshot.py init \
  --question "6項の二進多項式乗算の一般双線形ランクは16か17か" \
  --done "16積の係数表、または16積が不可能であることの検査可能な証明" \
  --fallback "5項の既知の値13を同じ方法で再証明する"

python3 skills/callshot/scripts/callshot.py call --branch root --type ladder \
  --hypothesis "制限の不等式で、5項の12積が不可能だと再証明できる" \
  --if-true "条件を満たす12積の台が0件になる" \
  --if-false "条件を満たす台が残る" \
  --check "正規化した台の全列挙" --stop "30分で終わらなければ打ち切る" \
  --next-true "同じ不等式を6項の16積に適用する" \
  --next-false "交差の条件を足して強化する" --p 70

python3 skills/callshot/scripts/callshot.py shot 1 \
  --result "657,800通りを列挙し、条件を満たす台は0件" \
  --tag confirmed --level C --claim "5項は12積では不可能" \
  --evidence restriction_bounds.py

python3 skills/callshot/scripts/callshot.py render
```

`render` は `TREE.md`（問いの木）、`LEDGER.md`（手の記録）、`CLAIMS.md`（主張の一覧）を書き出します。
`status` は、進行中の枝、結果待ちの手、札の内訳、見込みの当たり具合を表示します。

## 中身

| ファイル | 内容 |
|---|---|
| [SKILL.md](skills/callshot/SKILL.md) | 流れ、一手の書式、守ること、役割 |
| [references/move-vocabulary.md](skills/callshot/references/move-vocabulary.md) | 手の型と使いどころ |
| [references/deepening.md](skills/callshot/references/deepening.md) | 結果から次の問いを立てる問いかけ |
| [references/verification-levels.md](skills/callshot/references/verification-levels.md) | 検証の水準の定義 |
| [references/handoff-prompts.md](skills/callshot/references/handoff-prompts.md) | 依頼・報告・査読の文面の型 |
| [references/case-notes.md](skills/callshot/references/case-notes.md) | 決まりの元になった実例。外れた予測を含む |
| [scripts/callshot.py](skills/callshot/scripts/callshot.py) | 記録係。予測が結果より先にあることを守らせる |

## 考え方の出どころ

形は、MaryCache さんの [tsuzuri](https://github.com/MaryCache/tsuzuri) と [imozuru](https://github.com/MaryCache/imozuru) に倣いました。
tsuzuri からは、出力の前に意図を書かせ、単位ごとに記録して人が口を出せるようにする考え方を借りました。
imozuru からは、最初に問いと論点を書くこと、地図を持つこと、止めどきを手順に組み込むことを借りました。
決まりの中身は、3つの数学の研究課題を進めた経験から作っています。
