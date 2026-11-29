#!/usr/bin/env python3
"""callshot: 予測を先に書いてから確かめるための記録係。

記録は追記専用の events.jsonl に置く。予測 (call) は結果 (shot) より先にしか
書けず、書いた予測は書き換えられない。render が LEDGER.md・TREE.md・CLAIMS.md を作る。
標準ライブラリだけで動く。
"""
import argparse
import datetime
import json
import os
import sys

TYPES = {
    "ladder": "はしご",
    "twoside": "両面",
    "overprove": "証明しすぎ試験",
    "minimize": "最小化",
    "amplify": "増幅",
    "retarget": "的の付け替え",
    "failure-lemma": "失敗の定理化",
    "replicate": "独立再現",
    "statement": "定義の照合",
    "literature": "文献確認",
    "construct": "構成",
    "prove": "証明",
    "probe": "探り",
}
TAGS = {"confirmed": "確定", "refuted": "反証", "open": "未決", "cutoff": "打ち切り"}
LEVELS = {"L": "機械検証", "C": "再現可能な計算", "P": "文章の証明のみ", "none": "主張なし"}
OPEN_STATES = {"open"}
STATES = {
    "open": "進行中",
    "parked": "保留",
    "theorem": "定理で閉じた",
    "counterexample": "反例で閉じた",
    "interval": "未決の区間で閉じた",
    "dropped": "やめた",
}
BRANCH_LIMIT = 3


def die(message):
    sys.exit("callshot: " + message)


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


class Store:
    def __init__(self, directory):
        self.dir = directory
        self.path = os.path.join(directory, "events.jsonl")
        self.events = []
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as handle:
                self.events = [json.loads(line) for line in handle if line.strip()]

    def require(self):
        if not self.events:
            die(f"{self.path} がありません。先に init を実行してください。")

    def append(self, event):
        event["at"] = now()
        os.makedirs(self.dir, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        self.events.append(event)

    # 以下は events からの読み出し
    def branches(self):
        result = {}
        for event in self.events:
            if event["kind"] == "branch":
                result[event["id"]] = dict(event, state="open", why="")
            elif event["kind"] == "branch-state":
                result[event["id"]]["state"] = event["state"]
                result[event["id"]]["why"] = event["why"]
        return result

    def moves(self):
        result = {}
        for event in self.events:
            if event["kind"] in ("call", "quick"):
                result[event["id"]] = dict(event, shot=None, withdrawn=None)
            elif event["kind"] == "shot":
                result[event["move"]]["shot"] = event
            elif event["kind"] == "withdraw":
                result[event["move"]]["withdrawn"] = event
        return result

    def next_move_id(self):
        return 1 + sum(1 for event in self.events if event["kind"] in ("call", "quick"))


def cmd_init(store, args):
    if store.events:
        die("すでに初期化されています。")
    store.append({"kind": "init", "question": args.question, "done": args.done,
                  "fallback": args.fallback or []})
    store.append({"kind": "branch", "id": "root", "parent": None, "question": args.question})
    print(f"{store.path} を作成しました。枝 root を開きました。")


def cmd_branch_add(store, args):
    store.require()
    branches = store.branches()
    if args.id in branches:
        die(f"枝 {args.id} はすでにあります。")
    if args.parent not in branches:
        die(f"親の枝 {args.parent} がありません。")
    open_count = sum(1 for branch in branches.values()
                     if branch["state"] in OPEN_STATES and branch["id"] != "root")
    if open_count >= BRANCH_LIMIT and not args.over_limit:
        die(f"進行中の枝がすでに {open_count} 本あります（上限 {BRANCH_LIMIT}）。"
            "どれかを閉じるか保留にするか、--over-limit に理由を書いてください。")
    store.append({"kind": "branch", "id": args.id, "parent": args.parent,
                  "question": args.question, "over_limit": args.over_limit})
    print(f"枝 {args.id} を開きました。")


def cmd_branch_set(store, args):
    store.require()
    if args.id not in store.branches():
        die(f"枝 {args.id} がありません。")
    store.append({"kind": "branch-state", "id": args.id, "state": args.state, "why": args.why})
    print(f"枝 {args.id} を「{STATES[args.state]}」にしました。")


def check_branch(store, branch):
    branches = store.branches()
    if branch not in branches:
        die(f"枝 {branch} がありません。")
    if branches[branch]["state"] not in OPEN_STATES:
        die(f"枝 {branch} は「{STATES[branches[branch]['state']]}」です。先に open に戻してください。")


def cmd_call(store, args):
    store.require()
    check_branch(store, args.branch)
    if args.p is not None and not 0 <= args.p <= 100:
        die("--p は 0 から 100 の数で書いてください。")
    move = store.next_move_id()
    store.append({"kind": "call", "id": move, "branch": args.branch, "type": args.type,
                  "hypothesis": args.hypothesis, "if_true": args.if_true,
                  "if_false": args.if_false, "check": args.check, "stop": args.stop,
                  "next_true": args.next_true, "next_false": args.next_false, "p": args.p})
    print(f"手 #{move} の予測を記録しました。確かめたら shot {move} で結果を書いてください。")


def cmd_shot(store, args):
    store.require()
    moves = store.moves()
    if args.move not in moves or moves[args.move]["kind"] != "call":
        die(f"手 #{args.move} の予測がありません。先に call で予測を書いてください。")
    move = moves[args.move]
    if move["shot"]:
        die(f"手 #{args.move} の結果はすでに記録されています。結果は書き換えられません。")
    if move["withdrawn"]:
        die(f"手 #{args.move} は取り下げ済みです。")
    if args.claim and args.level == "none":
        die("--claim を書くときは --level に L・C・P のどれかを付けてください。")
    if args.tag == "cutoff" and args.claim:
        die("打ち切りから主張は作れません。調べた範囲は --surprise に書いてください。")
    if args.tag == "cutoff" and not args.surprise:
        die("打ち切りのときは --surprise に、どこまで調べて何が残ったかを書いてください。")
    store.append({"kind": "shot", "move": args.move, "result": args.result, "tag": args.tag,
                  "level": args.level, "surprise": args.surprise, "claim": args.claim,
                  "evidence": args.evidence or [], "spawn": args.spawn or []})
    print(f"手 #{args.move} の結果を記録しました（{TAGS[args.tag]}）。")
    if args.spawn:
        print("派生した問いは branch add で枝にするか、理由を付けて見送ってください。")


def cmd_withdraw(store, args):
    store.require()
    moves = store.moves()
    if args.move not in moves or moves[args.move]["kind"] != "call":
        die(f"手 #{args.move} の予測がありません。")
    if moves[args.move]["shot"] or moves[args.move]["withdrawn"]:
        die(f"手 #{args.move} はすでに閉じています。")
    store.append({"kind": "withdraw", "move": args.move, "why": args.why})
    print(f"手 #{args.move} を取り下げました。")


def cmd_quick(store, args):
    store.require()
    check_branch(store, args.branch)
    move = store.next_move_id()
    store.append({"kind": "quick", "id": move, "branch": args.branch, "expect": args.expect,
                  "result": args.result, "miss": args.miss})
    print(f"略式の手 #{move} を記録しました。")
    if args.miss:
        print("予想が外れました。外れた理由を調べる手を call で立ててください。")


def tree_lines(branches, moves, parent, depth):
    lines = []
    for branch in branches.values():
        if branch["parent"] != parent:
            continue
        count = sum(1 for move in moves.values() if move["branch"] == branch["id"])
        note = f" — {branch['why']}" if branch["why"] else ""
        lines.append(f"{'  ' * depth}- **{branch['id']}** [{STATES[branch['state']]}] "
                     f"{branch['question']}（手 {count}）{note}")
        lines += tree_lines(branches, moves, branch["id"], depth + 1)
    return lines


def cmd_render(store, args):
    store.require()
    branches, moves = store.branches(), store.moves()
    init = store.events[0]
    tree = ["# 問いの木", "", f"**問い**: {init['question']}", "", f"**決着の形**: {init['done']}", ""]
    if init["fallback"]:
        tree += ["**届かなくても残る成果**:", ""] + [f"- {item}" for item in init["fallback"]] + [""]
    tree += tree_lines(branches, moves, None, 0)
    pending = [question for move in moves.values() if move["shot"]
               for question in move["shot"]["spawn"]]
    if pending:
        tree += ["", "## 派生した問い（枝にするか見送るかを決める）", ""] + [f"- {q}" for q in pending]

    ledger = ["# 手の記録", ""]
    for move in moves.values():
        if move["kind"] == "quick":
            mark = "外れ" if move["miss"] else "当たり"
            ledger += [f"- 手 #{move['id']}（略式・{move['branch']}・{mark}）"
                       f"予想: {move['expect']} ／ 結果: {move['result']}", ""]
            continue
        p = "" if move["p"] is None else f"（真である見込み {move['p']:g}%）"
        ledger += [f"## 手 #{move['id']}　{TYPES[move['type']]}　枝 {move['branch']}", "",
                   f"- 仮説: {move['hypothesis']}{p}",
                   f"- 予測（真なら）: {move['if_true']}",
                   f"- 予測（偽なら）: {move['if_false']}",
                   f"- 判定方法: {move['check']}",
                   f"- 打ち切り条件: {move['stop']}",
                   f"- 次の手（真なら）: {move['next_true']}",
                   f"- 次の手（偽なら）: {move['next_false']}",
                   f"- 予測を書いた時刻: {move['at']}"]
        if move["withdrawn"]:
            ledger += [f"- **取り下げ**: {move['withdrawn']['why']}", ""]
        elif move["shot"]:
            shot = move["shot"]
            ledger += [f"- **結果**（{shot['at']}）: {shot['result']}",
                       f"- **札**: {TAGS[shot['tag']]}　**水準**: {LEVELS[shot['level']]}"]
            if shot["surprise"]:
                ledger.append(f"- **予測との差**: {shot['surprise']}")
            if shot["claim"]:
                ledger.append(f"- **主張**: {shot['claim']}")
            if shot["evidence"]:
                ledger.append("- **根拠**: " + "、".join(f"`{item}`" for item in shot["evidence"]))
            for question in shot["spawn"]:
                ledger.append(f"- **派生した問い**: {question}")
            ledger.append("")
        else:
            ledger += ["- **結果待ち**", ""]

    claims = ["# 主張の一覧", "",
              "L は機械検証、C は再現可能な計算、P は文章の証明のみ。", "",
              "| 水準 | 主張 | 手 | 根拠 |", "|---|---|---|---|"]
    for move in moves.values():
        shot = move.get("shot")
        if shot and shot["claim"]:
            evidence = "、".join(f"`{item}`" for item in shot["evidence"]) or "—"
            claims.append(f"| {shot['level']} | {shot['claim']} | #{move['id']} | {evidence} |")

    for name, lines in (("TREE.md", tree), ("LEDGER.md", ledger), ("CLAIMS.md", claims)):
        with open(os.path.join(store.dir, name), "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines).rstrip() + "\n")
    print(f"{store.dir} に TREE.md・LEDGER.md・CLAIMS.md を書き出しました。")


def cmd_status(store, args):
    store.require()
    branches, moves = store.branches(), store.moves()
    print("進行中の枝:")
    for branch in branches.values():
        if branch["state"] in OPEN_STATES:
            print(f"  {branch['id']}: {branch['question']}")
    waiting = [move["id"] for move in moves.values()
               if move["kind"] == "call" and not move["shot"] and not move["withdrawn"]]
    print("結果待ちの手: " + (", ".join(f"#{i}" for i in waiting) or "なし"))
    done = [move for move in moves.values() if move["kind"] == "call" and move["shot"]]
    decided = [move for move in done if move["shot"]["tag"] in ("confirmed", "refuted")]
    surprises = sum(1 for move in done if move["shot"]["surprise"])
    print(f"結果の出た手: {len(done)}（確定 {sum(m['shot']['tag'] == 'confirmed' for m in done)}・"
          f"反証 {sum(m['shot']['tag'] == 'refuted' for m in done)}・"
          f"未決 {sum(m['shot']['tag'] == 'open' for m in done)}・"
          f"打ち切り {sum(m['shot']['tag'] == 'cutoff' for m in done)}）")
    print(f"予測との差を書いた手: {surprises}")
    scored = [move for move in decided if move["p"] is not None]
    if scored:
        brier = sum((move["p"] / 100 - (move["shot"]["tag"] == "confirmed")) ** 2
                    for move in scored) / len(scored)
        print(f"見込みの当たり具合（Brier、0 が最良・0.25 が五分五分と同じ）: {brier:.3f}（{len(scored)} 手）")
    counts = {}
    for move in moves.values():
        if move["kind"] == "call":
            counts[move["type"]] = counts.get(move["type"], 0) + 1
    if counts:
        print("手の型: " + "、".join(f"{TYPES[key]} {value}" for key, value in
                                   sorted(counts.items(), key=lambda item: -item[1])))
    quick = [move for move in moves.values() if move["kind"] == "quick"]
    if quick:
        print(f"略式の手: {len(quick)}（外れ {sum(1 for move in quick if move['miss'])}）")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", default="callshot", help="記録の置き場（既定: ./callshot）")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="問いと決着の形を書いて始める")
    p.add_argument("--question", required=True)
    p.add_argument("--done", required=True, help="何が出たら答えたことになるか")
    p.add_argument("--fallback", action="append", help="届かなくても残る成果（複数可）")
    p.set_defaults(run=cmd_init)

    p = sub.add_parser("branch", help="問いの木の枝")
    branch = p.add_subparsers(dest="action", required=True)
    q = branch.add_parser("add")
    q.add_argument("id")
    q.add_argument("--parent", default="root")
    q.add_argument("--question", required=True)
    q.add_argument("--over-limit", help="上限を超えて開く理由")
    q.set_defaults(run=cmd_branch_add)
    q = branch.add_parser("set")
    q.add_argument("id")
    q.add_argument("--state", required=True, choices=STATES)
    q.add_argument("--why", required=True)
    q.set_defaults(run=cmd_branch_set)

    p = sub.add_parser("call", help="確かめる前に予測を書く")
    p.add_argument("--branch", required=True)
    p.add_argument("--type", required=True, choices=TYPES)
    p.add_argument("--hypothesis", required=True)
    p.add_argument("--if-true", required=True, help="仮説が真なら何が見えるか")
    p.add_argument("--if-false", required=True, help="仮説が偽なら何が見えるか")
    p.add_argument("--check", required=True, help="何をどう確かめるか")
    p.add_argument("--stop", required=True, help="打ち切り条件")
    p.add_argument("--next-true", required=True)
    p.add_argument("--next-false", required=True)
    p.add_argument("--p", type=float, help="仮説が真である見込み（0〜100）")
    p.set_defaults(run=cmd_call)

    p = sub.add_parser("shot", help="確かめた結果を書く")
    p.add_argument("move", type=int)
    p.add_argument("--result", required=True, help="観察したこと。解釈は混ぜない")
    p.add_argument("--tag", required=True, choices=TAGS)
    p.add_argument("--level", required=True, choices=LEVELS)
    p.add_argument("--surprise", help="予測との差。外れたなら、どの前提が違っていたか")
    p.add_argument("--claim", help="この手で主張として残す文")
    p.add_argument("--evidence", action="append", help="根拠のファイルや定理名（複数可）")
    p.add_argument("--spawn", action="append", help="派生した問い（複数可）")
    p.set_defaults(run=cmd_shot)

    p = sub.add_parser("withdraw", help="結果を書く前の予測を取り下げる")
    p.add_argument("move", type=int)
    p.add_argument("--why", required=True)
    p.set_defaults(run=cmd_withdraw)

    p = sub.add_parser("quick", help="略式の手（一行）")
    p.add_argument("--branch", required=True)
    p.add_argument("--expect", required=True)
    p.add_argument("--result", required=True)
    p.add_argument("--miss", action="store_true", help="予想が外れた")
    p.set_defaults(run=cmd_quick)

    p = sub.add_parser("render", help="TREE.md・LEDGER.md・CLAIMS.md を書き出す")
    p.set_defaults(run=cmd_render)
    p = sub.add_parser("status", help="現状の要約")
    p.set_defaults(run=cmd_status)

    args = parser.parse_args()
    args.run(Store(args.dir), args)


if __name__ == "__main__":
    main()
