# ADR-0001: ActorTemplate はクラスタ内のコントローラが Git から反映し、CI にはクラスタへの書き込み権限を渡さない

- ステータス: 提案中(Proposed)
- 日付: 2026-12-04
- 関連: [本文 §3 要件](../actor-template-deployment.md#3-要件-actortemplate-を更新するためにやらなければいけないこと) / [本文 §5 打ち手](../actor-template-deployment.md#5-問3-打ち手代替案) / [ADR-0002](0002-actor-template-naming.md) / [ADR-0003](0003-actor-template-retention.md)

## 背景と目的

- エージェントのイメージを更新するには、新しいイメージ(digest)を持つ ActorTemplate を ate-api-server に登録する必要がある。ActorTemplate は作成後に変更できないので、更新のたびに新しい名前で登録することになる(本文 §2.1, §2.2)。
- ActorTemplate は k8s のオブジェクトではない。Substrate 独自の API(ate-api-server)に登録され、PostgreSQL に保存される(本文 §1)。このため、クラスタ内の k8s リソースの管理に採用済みの Config Sync では反映できない(本文 §4.3)。
- 素直な方式では、CI が `kubectl ate create actor-template` を実行する。この CLI は kubeconfig でクラスタに接続し、ate-api-server の Pod に port-forward してから書き込む。そのため CI に次の 3 つが必要になる(本文 §4.2)。
  - GKE の認証情報
  - `pods/portforward` の `create` 権限
  - ate-api の書き込みロール
- 一方、このプロジェクトには先行する決定がある。**GitOps(Config Sync)を採用し、その理由の一つとして「CI にクラスタへの書き込み権限を渡さない」という運用方針を置いている**(本文 §0)。
  - この方針を文書化した ADR はまだない。この方針自体を ADR として残すことを推奨する。
  - 本 ADR はこの方針を前提として扱い、方針を満たさない案も比較のために評価に含める。
- 本 ADR では、**ActorTemplate を「誰が」「どの経路で」ate-api に書き込むか**、つまり反映方式を決める。論点の中心は「CI がクラスタへの書き込み権限を持つか」である。
- 課題は本文 §3 の要件から次のように引き継ぐ。
  - 課題1 [Must]: CI が k8s API にも ate-api にも書き込めない状態を保つ(← N1)
  - 課題2 [Must]: Git の変更から新しいテンプレートが冪等に登録される(← F1, F2)
  - 課題3 [Must]: golden snapshot が ready になってから現行テンプレート名を切り替える。失敗したら検知でき、旧版のまま止まる(← F3, F4)
  - 課題4 [Must]: GKE がサポートする Substrate のまま実現する(← N2)
  - 課題5 [Want]: クラスタを作り直したときに Git からテンプレート一式が揃う(← F8)
  - 課題6 [Want]: 古い世代を安全に片付ける仕組みを組み込める(← F7。ルールの中身は ADR-0003)
  - 課題7 [Want]: 反映の状態と由来を追跡できる(← F9)
  - 課題8 [Want]: 開発・運用・アップグレード追従のコストが小さい(← N3, N4)
- スコープ外:
  - F5(既存 Actor の移行)を誰が担当するか。本文 §6 の未決事項とする。
  - F6(ロールバック)の実現方法。命名の決め方に依存するので ADR-0002 で扱う。

## DecisionDriver

- DD1 [Must]: CI が持つ書き込み先が Artifact Registry と Git(PR)だけで、k8s API と ate-api への経路も権限もない(← 課題1)
  - Git への書き込みは PR のレビューを経由するので、方針の範囲内とみなす。
- DD2 [Must]: Git に書かれた内容から、同じ内容なら同じ結果になるように冪等に登録される(← 課題2)
- DD3 [Must]: 「作成 → golden tag が ready → 現行名の切り替え」の順序と、失敗時に旧版を維持することを、仕組みとして保証できる(← 課題3)
- DD4 [Must]: upstream / GKE 版の Substrate をそのまま使い、フォークに依存しない(← 課題4)
- DD5 [Want]: クラスタを作り直したとき、人の操作なしに Git からテンプレートが揃う(← 課題5)
- DD6 [Want]: 世代管理のルール(ADR-0003)を実装する場所がある(← 課題6)
- DD7 [Want]: 反映状態と由来の commit を、k8s(`kubectl` や Config Sync の同期状態)から確認できる(← 課題7)
- DD8 [Want]: 開発・運用・アップグレード追従のコストが小さい(← 課題8)

## 選択肢

- 案1: **CI から直接書く**。GitHub Actions が `get-gke-credentials` で kubeconfig を取得し、`kubectl ate create actor-template` を実行する。
- 案2: **CI から直接書く(最小権限)**。ate-api を内部 LB で公開し、CI は `--endpoint` でそこへ直接つなぐ。CI に渡すのは ate-api の editor ロール(対象の atespace だけ)にし、k8s の権限は渡さない。
- 案3: **Config Sync で ConfigMap と Job を配る**。Git に置いた Job がクラスタ内の ServiceAccount で `kubectl-ate` を実行する。
- 案4: **自前 CRD とコントローラ**。Git に `AgentTemplate` CR を置いて Config Sync で同期し、クラスタ内のコントローラが ate-api に反映して status に結果を書く。
- 検討したが論外とした案:
  - 案X: kagent が使う Substrate のフォーク(ActorTemplate が CRD になっている)。DD4 を満たさない。
  - 案Y: 人が手で `kubectl ate` を実行する。Git の変更から反映される仕組みにならず、DD2 を満たさない。

## 評価マトリクス

| DD | 重み | 案1 CI 直接 | 案2 CI 直接・最小権限 | 案3 ConfigMap と Job | 案4 CRD とコントローラ |
|---|---|---|---|---|---|
| DD1 CI に書き込み権限なし | Must | ×(kubeconfig、port-forward、ate-api のロール) | ×(ate-api のロールと到達経路) | ○ | ○ |
| DD2 冪等な登録 | Must | ○(CI のスクリプトで実装できる) | ○ | △(存在チェックのスクリプト頼み。付録A-1) | ○(名前がハッシュで、Reconcile が冪等) |
| DD3 準備待ちと切り替えの保証 | Must | ○(CI が待てる。ただし切り替え先の ConfigMap もクラスタへの書き込み) | ○(同左) | △(Job と現行名の連動を自分で作る必要がある。付録A-2) | ○(Reconcile の中で順序を保証する) |
| DD4 GKE 版のまま | Must | ○ | ○ | ○ | ○ |
| DD5 Git から自動で作り直せる | Want | △(CI の再実行が必要) | △ | ○(Git に残っている Job が再実行される) | ○ |
| DD6 世代管理を実装する場所 | Want | △(CI のスクリプト) | △ | ×(Job は一度実行するだけ) | ○ |
| DD7 k8s から状態が見える | Want | △(CI のログ) | △ | △(Job のログ) | ○(CR の status と conditions) |
| DD8 コストが小さい | Want | ○ | ○ | ○ | △(コントローラの開発・運用と、gRPC クライアントの追従) |

## DecisionOutcome

- **案4(自前 CRD とコントローラ)を採用する。CI にはクラスタへの書き込み権限を渡さない。**
- 理由:
  - Must の DD1 から DD4 をすべて ○ で満たすのは案4だけである。
  - 案1・案2 は DD1 が × である。案2 は k8s の権限を外せるが、ate-api への書き込みは実質的にクラスタの状態変更なので、方針を満たさない。
  - 案3 は DD1 を満たすが、DD2 と DD3 が △ である。どちらもスクリプトや運用で補う必要があり、仕組みとしては保証できない。
  - 案4 の Want で不利なのは DD8 だけで、DD5 から DD7 では優位である。
- 移行の段取り: 案3 は PoC の期間に限り、暫定で使う。目的は、クラスタ内の ServiceAccount から ate-api に到達して認証できるかを確かめることである(本文 §8 #1–#3)。本番の反映経路は案4 にする。
- Good:
  - CI の権限が Artifact Registry への push と設定リポジトリへの PR に限られ、方針を満たす(← DD1)
  - クラスタを作り直しても、Config Sync が CR を同期すればコントローラがテンプレートを揃える(← DD5)
  - 世代管理を Reconcile の中に実装できる(← DD6)
  - `kubectl get agenttemplates` で現行名、ready の状態、由来の commit が見える(← DD7)
- Bad:
  - コントローラ(kubebuilder と gRPC クライアント)を自分たちで開発・運用する必要がある(← DD8)
  - Substrate の API が変わったら追従が要る。アップグレードの runbook に「コントローラの互換性確認」を加える(← DD8)
- Natural:
  - CI 側では、設定リポジトリに PR を出すための GitHub App トークンの管理が新たに必要になる。
  - コントローラの ServiceAccount に、ate-api の AccessPolicy で対象の atespace の editor ロールを付与する。必要な最小ロールは未確認(本文 §8 #2)。
  - 現行テンプレート名を Actor 作成側へ伝える経路(CR の status、または Config Sync の管理から外した ConfigMap)を決める。

## ProsAndCons

- 案1: CI 直接
  - Good: 最も実装が少なく、ドキュメントの手順をそのまま使える(← DD8)
  - Good: CI の中で順序を制御できる(← DD2, DD3)
  - Bad: CI に GKE の認証情報、`pods/portforward` の create 権限、ate-api のロールが必要になる。port-forward は NetworkPolicy も迂回する(← DD1。本文 §4.2)
  - Bad: 状態が CI のログにしか残らない(← DD7)
- 案2: CI 直接(最小権限)
  - Good: k8s RBAC と port-forward が不要になり、案1 より権限が狭い(← DD1 の部分的な改善)
  - Bad: ate-api を CI から到達できる場所に公開する必要があり、ate-api への書き込みロールも残る(← DD1)
  - Bad: 状態の見え方は案1 と同じ(← DD7)
- 案3: ConfigMap と Job
  - Good: 書き込むのはクラスタ内の Job だけになり、方針を満たす(← DD1)
  - Good: コードをほとんど書かずに始められる(← DD8)
  - Bad: 冪等性と切り替えの連動をシェルスクリプトで作る必要がある(← DD2, DD3。付録A)
  - Bad: 世代管理を置く場所がない(← DD6)
  - Natural: `ttlSecondsAfterFinished` を付けると、Config Sync が Job を作り直して再実行する。付けないこと(本文 §5 案B)
- 案4: CRD とコントローラ
  - 上の DecisionOutcome を参照。

## 付録

### A. 案3 が DD2・DD3 で △ になる理由

1. **冪等性(DD2)**: Job の中身は「存在を確認して、なければ作成」のスクリプトになる。`get` の失敗が「存在しない」のか「通信エラー」なのかを区別しにくく、確実に冪等にはならない。同じ名前で作成したときのエラーコード(本文 §8 #5)が分かれば改善できる。
2. **切り替え(DD3)**: 現行名を書く ConfigMap を Job が更新する場合、その ConfigMap を Git の管理下に置くと Config Sync と書き合いになる。Git の管理から外す必要があり、「Git が正」という性質が一部崩れる。

### B. 根拠

本文 §4.2 の [根拠] を参照(kubectl-ate.md、architecture.md、port-forward の RBAC)。
