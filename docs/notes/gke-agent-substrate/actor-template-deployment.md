# GKE Agent Substrate: エージェントのイメージ(ActorTemplate)をどう反映するか

> 調査日: 2026-12-04 / 対象: GKE 上の Agent Substrate(upstream `agent-substrate/substrate` と GKE 向け `ai-on-gke/substrate-gke`)
>
> 根拠は各節の **[根拠]** に引用元リンク付きで示しています。引用は短く留め、残りは自分の言葉で要約しています。
> ドキュメントに書かれておらず推測で補った箇所には **(推測)** と付けています。最終的には PoC で確かめてください。

---

## 0. 前提とこのドキュメントの問い

### 管理の分担(前提)

| 層 | 管理手段 |
|---|---|
| GKE の外側(VPC、クラスタ、ノードプール、IAM、バケット) | Terraform |
| GKE の中の k8s リソース | Config Sync(GitOps) |
| Agent Substrate 本体(`ate-system` など) | Substrate のインストーラ(`ate-setup`)と upgrade runbook |

ノードプールは `system` / `ate-system-infra` / `ate-postgres` / `microvm` の 4 つです。

### 運用ポリシー

**CI にクラスタへの書き込み権限を渡さない。** これが GitOps(Config Sync)を採用した理由の一つです。

### このドキュメントの構成

| 部 | 節 | 内容 |
|---|---|---|
| 背景知識 | §1–§2 | エージェントのイメージ(= ActorTemplate)がどうやってクラスタに反映されるか |
| **1. 要件** | **§3** | ActorTemplate を更新するために**やらなければいけないこと**(実現したい機能) |
| 問題の確認 | §4 | 素直にやるとどうなるか。なぜ CI がクラスタへの書き込み権限を持つことになるか |
| **2. 打ち手** | **§5** | 要件を実現できる打ち手と、その比較 |
| **3. 意思決定** | **§6 → [adr/](adr/)** | ADR-0001(反映方式と CI の権限)、ADR-0002(テンプレートの命名)、ADR-0003(世代の保持と削除) |
| 実行計画 | §7–§8 | 進め方と、PoC で確認すること |

### TL;DR

- エージェントのイメージは **ActorTemplate** に書きます。ActorTemplate は **k8s リソースではありません**。Substrate 独自の API(ate-api-server)に登録され、Postgres に保存されるオブジェクトです。このため `kubectl apply` でも Config Sync でも扱えません。
- ActorTemplate は**作成後に変更できません**。イメージを更新するときは「新しい名前で新しいテンプレートを作る」ことになります。作成時には Substrate が golden snapshot を自動で作ります。
- 素直な方式では、CI が `kubectl ate create actor-template` を実行します。この CLI は kubeconfig を使い、**ate-api-server の Pod に port-forward して書き込みます**。そのため CI には次の 3 つが必要になり、ポリシーに反します。
  - GKE の認証情報
  - `pods/portforward` の `create` 権限
  - ate-api の書き込みロール
- 代替案の基本は **pull 型** です。CI がするのは「イメージの push」と「設定リポジトリへの PR」だけにします。ate-api への書き込みは、**クラスタ内のコンポーネントが自分の ServiceAccount で行います**。
  - **案A(推奨)**: 自前 CRD と小さなコントローラ。Git の内容を ActorTemplate に変換します。
  - **案B(PoC 向け)**: Config Sync で ConfigMap と Job を配り、Job の中で `kubectl-ate` を実行します。
  - 案C(参考): kagent が使っている Substrate のフォーク版では ActorTemplate が CRD になっています。ただしフォークなので GKE のサポート外です。
- ActorTemplate の更新でやるべきことは、イメージの登録だけではありません。合わせて 9 つの機能が必要です(§3)。冪等な登録、golden snapshot の準備待ち、現行テンプレートの切り替え、ロールバック、世代管理などです。
- 意思決定は ADR 3 本にまとめました。
  - [ADR-0001](adr/0001-actor-template-reflection-method.md): 案A(自前 CRD とコントローラ)を採用します。**CI にはクラスタへの書き込み権限を渡しません**。
  - [ADR-0002](adr/0002-actor-template-naming.md): テンプレート名は **`<エージェント名>-<中身のハッシュ>`** にします。Git のファイル名は変えません。
  - [ADR-0003](adr/0003-actor-template-retention.md): **現行 + 直近 N 世代 + 使用中のもの**を残します。自動削除は、使用中の判定方法を確かめるまで行いません。

---

## 1. 前提知識: Substrate には 2 種類のオブジェクトがある

Agent Substrate には **k8s の CRD** と **Substrate API のオブジェクト** の 2 種類があり、扱い方がまったく異なります。

| リソース | 種類 | 保存先 | 操作方法 | Config Sync で管理できるか |
|---|---|---|---|---|
| `WorkerPool` | CRD(`ate.dev`) | etcd(kube-apiserver) | マニフェストを apply | ◯ |
| `SandboxConfig` | クラスタスコープの CRD(`ate.dev`) | etcd | マニフェストを apply | ◯(インストーラが作ったものは除く) |
| `ActorTemplate` | Substrate API オブジェクト | ate-api-server の状態ストア(PostgreSQL) | `kubectl ate create actor-template -f` | **✕** |
| `Actor` / `Tag` / Atespace / EgressPolicy | Substrate API オブジェクト | 同上 | `kubectl ate ...` / gRPC | ✕ |

**[根拠]**

- GKE のインストールガイドによると、インストーラがクラスタに入れる CRD は WorkerPool と SandboxConfig の 2 つです。ActorTemplate と Actor は k8s リソースではなく、`kubectl ate` プラグイン経由で Agent Substrate API を使って管理すると明記されています。 — [Install Agent Substrate on GKE](https://docs.cloud.google.com/kubernetes-engine/ai-ml/install-overview-substrate?hl=en)
- GKE の概要ページは、ActorTemplate を Actor の設計図(コンテナイメージ、環境変数、計算リソース)と説明し、"isn't a Kubernetes resource" と書いています。 — [About Agent Substrate](https://docs.cloud.google.com/kubernetes-engine/ai-ml/about-agent-substrate?hl=en)
- upstream のアーキテクチャ文書によると、ActorTemplate はコントロールプレーンの状態ストアに保存され、k8s オブジェクトではありません。Actor と Worker のレコードは PostgreSQL にあります。 — [architecture.md](https://github.com/agent-substrate/substrate/blob/main/docs/concepts/architecture.md)
- upstream の API ガイドでは、ActorTemplate は protojson 形式の API オブジェクトです。例の YAML にも `apiVersion` と `kind` がありません。 — [api-guide.md](https://github.com/agent-substrate/substrate/blob/main/docs/reference/api-guide.md)

### 全体像

```mermaid
flowchart LR
  subgraph K8S["kube-apiserver(Config Sync が届く世界)"]
    WP[WorkerPool CRD] -->|atecontroller が生成| DEP[Deployment]
    DEP --> WPOD["ワーカー Pod<br/>image = WorkerPool.spec.workerImage<br/>(Substrate 付属の ateom など)"]
    SC[SandboxConfig CRD]
  end
  subgraph ATE["ate-api-server(Config Sync が届かない世界)"]
    AT["ActorTemplate<br/>containers[].image = エージェントのイメージ"]
    AC[Actor]
    TAG[Tag / golden snapshot]
  end
  PG[(PostgreSQL)]
  GCS[(Cloud Storage<br/>snapshots)]
  AT --> PG
  AC --> PG
  TAG --> GCS
  AC -. "sandbox として中で動く" .-> WPOD
```

### 2 つの「イメージ」を混同しないこと

| 項目 | 書く場所 | 中身 | 誰が用意するか |
|---|---|---|---|
| `workerImage` | WorkerPool(CRD) | ワーカー Pod のイメージ。sandbox を抱えて管理する常駐プロセス | Substrate 付属。本体とバージョンを揃える |
| `containers[].image` | ActorTemplate(API オブジェクト) | **エージェント本体**。sandbox の中で動く | 自分でビルドする |

**[根拠]** API ガイドは、テンプレートのコンテナは sandbox の中で動き、プールの `workerImage` は sandbox を抱えるワーカープロセスとして動くので、両者は独立している、と説明しています。 — [api-guide.md](https://github.com/agent-substrate/substrate/blob/main/docs/reference/api-guide.md)

このドキュメントが扱うのは後者、**エージェント本体のイメージ**です。

---

## 2. 問1: エージェントのイメージはどうやって反映されるか

### 2.1 イメージは ActorTemplate に digest で固定して書く

```yaml
# ActorTemplate(protojson 形式。apiVersion / kind はない)
metadata:
  atespace: research
  name: research-agent-3f9c2a1b       # バージョンごとに別の名前にする(後述)
sandboxConfig:
  sandboxClass: SANDBOX_CLASS_MICROVM # 必須。一致する WorkerPool にしか載らない
  configName: microvm                 # クラスタスコープの SandboxConfig を指す
containers:
- name: agent
  image: asia-northeast1-docker.pkg.dev/PROJECT/agents/research-agent@sha256:<digest>  # digest 必須
  wakeupProbe:                        # 任意だが付けることを推奨
    httpGet: {port: 8080, path: /readyz}
workerSelector:
  matchLabels: {workload: research}   # WorkerPool の metadata.labels と一致させる
snapshotsConfig: { ... }              # 必須(storageLocation など)
resources:
  limits: {cpuMillicores: 2000, memoryBytes: 4294967296}
```

API ガイドから読み取れる要点は次のとおりです。

- **`image` は digest 付き(`name@sha256:...`)が必須です。** タグだけの指定は受け付けられません。
- **`sandboxConfig.sandboxClass` は必須です。** ガイドはこれを「スケジューリングの硬いゲート」と呼んでいます。一致するクラスの SandboxConfig が存在しないと、テンプレートの作成自体が拒否されます。
- **`env` に書けるのはリテラル値だけです。** `valueFrom` や `envFrom` は使えません。k8s Secret をそのまま渡すことはできないので、クレデンシャルは egress 側で注入する仕組みを使います。
- **リソースの合計チェックは作成時に行われません。** 各コンテナの limits は作成時に個別に検証されます。しかし合計が actor のサイズに収まるかは、最初の actor が起動したときに初めて確認されます。合計が合わないテンプレートも API には受け付けられ、最初の actor で失敗します。

**[根拠]** [api-guide.md](https://raw.githubusercontent.com/agent-substrate/substrate/main/docs/api-guide.md) の "ActorTemplate: The Workload Blueprint" 節

### 2.2 テンプレートは変更できない → イメージ更新 = 新しいテンプレートの作成

- テンプレートは作成後に変更できません。ガイドはテンプレートを "an immutable state root"(変更不可の状態の起点)と表現しています。コードを変えたときは `v2` のように**新しい名前でテンプレートを作る**よう推奨しています。
- CLI リファレンスにも、テンプレートを `apply` や `update` で更新する方法は載っていません。変更するには「削除して作り直す」か「新しいテンプレートを作って、サスペンド中の Actor をそちらへ付け替える」かのどちらかです。

**[根拠]** [api-guide.md](https://raw.githubusercontent.com/agent-substrate/substrate/main/docs/api-guide.md)、[kubectl-ate.md](https://github.com/agent-substrate/substrate/blob/main/docs/reference/kubectl-ate.md)

> 💡 普通の Deployment のように「image タグを書き換えて apply すればローリング更新される」という仕組みは**ありません**。「テンプレート名にバージョンを含め、作るたびに新しいテンプレートが増えていく」モデルです。

### 2.3 テンプレートを作ると裏で何が起きるか(golden snapshot)

`CreateActorTemplate` は単なるレコードの登録ではありません。Substrate は次の手順を自動で実行します。

```mermaid
sequenceDiagram
  participant C as 呼び出し元(CLI / コントローラ)
  participant API as ate-api-server
  participant W as WorkerPool のワーカー
  participant GCS as Cloud Storage
  C->>API: CreateActorTemplate
  API->>W: 予約済み atespace "ate-golden" に一時的な golden actor を作成・起動
  W-->>API: readiness(wakeupProbe)または warm-up 待ちのあとで suspend
  API->>GCS: テンプレート UID 名の published tag を作り、snapshot をコピー
  API->>API: golden actor を削除し、status.goldenSnapshotStatus.goldenTag に記録
```

ここから実際の運用に効く点が 3 つあります。

1. **テンプレートの作成には時間がかかり、失敗することもあります。** 実際にイメージを起動してスナップショットを取るからです。全コンテナに `wakeupProbe` があれば、デフォルトの約 20 秒の待ち時間を省略できます。
2. **golden tag ができる前に作られた Actor はスナップショットなしで cold boot します。** 後から tag が ready になってもその Actor は切り替わりません。したがって「テンプレートを作る → golden tag が ready になるのを待つ → 本番の Actor に使わせる」という順番を、仕組みとして保証する必要があります。
3. **作成を担当する側が、golden tag の状態を見張る責任を持ちます。** CI でもコントローラでも同じです。

**[根拠]** [api-guide.md](https://raw.githubusercontent.com/agent-substrate/substrate/main/docs/api-guide.md) の "Operational Workflow" 節と wakeupProbe の説明

### 2.4 既存の Actor への反映

- **新しく作る Actor**: `CreateActor` を呼ぶときにテンプレート名を指定します。つまり Actor を作るアプリやバックエンドが「今使うべきテンプレート名」を知っている必要があります。ここが GitOps と繋ぐときのポイントになります。
- **既存の Actor**: `kubectl ate update actor <name> --template=<新テンプレート>` で付け替えます。ただし付け替えられるのは **SUSPENDED 状態の Actor だけ**です。
- **サイズ(`resources`)の変更**: microVM を FULL スコープで restore するとスナップショットに保存されたサイズが使われます。新しいサイズが効くのは次の cold boot からです。

**[根拠]** [kubectl-ate.md](https://github.com/agent-substrate/substrate/blob/main/docs/reference/kubectl-ate.md)、[api-guide.md](https://raw.githubusercontent.com/agent-substrate/substrate/main/docs/api-guide.md)

### 2.5 古いテンプレートを消すときの注意

- テンプレートを削除すると、その **golden actor と golden snapshot(golden tag)も一緒に削除されます**。
- tag から作られた Actor は、最初に自分で suspend するまでその tag のスナップショットを借りています。ガイドは、tag を使っている Actor が残っている状態で tag を消すと、その Actor は resume できなくなると警告しています。しかも**この削除は今のところ防がれません**。

**[根拠]** [kubectl-ate.md](https://github.com/agent-substrate/substrate/blob/main/docs/reference/kubectl-ate.md)、[api-guide.md](https://raw.githubusercontent.com/agent-substrate/substrate/main/docs/api-guide.md)

→ 古いテンプレートの**自動削除は危険**です。「N 世代残す」「使用中の Actor がいないことを確認してから消す」といったルールを決める必要があります。

### 2.6 まとめ: 「イメージを push するだけ」で済まない理由

| 普通の Deployment | ActorTemplate |
|---|---|
| k8s オブジェクトなので apply で反映される | **k8s 外**。ate-api に gRPC で登録する |
| タグで指定できる | **digest 必須** |
| spec を書き換えるとローリング更新される | **変更不可**。新しい名前のテンプレートを作る |
| apply すれば終わり | **golden snapshot の作成**を待つ必要がある |
| Pod は自動で入れ替わる | 既存の Actor は **SUSPENDED のときに手動で付け替える** |
| 古い ReplicaSet は自動で片付く | 古いテンプレートの削除は**利用中の Actor を壊しうる** |
| 利用側は Service 名を知っていればよい | 利用側は**現行のテンプレート名**を知る必要がある |

### 2.7 補足: テンプレートは複数持てる。保存しているのは ate-api-server

- **複数持てます。** テンプレートは atespace の中で名前によって区別されます。CLI には atespace 内のテンプレートを一覧表示するコマンド(`kubectl ate get actor-templates -a <atespace>`)があります。数の上限は文書化されていません。
- **atespace をまたいでも持てます。** atespace は、テンプレート、Actor、tag、ポリシーをまとめるスコープです。
- **保存先は 2 か所です。**
  - テンプレートの定義: ate-api-server がコントロールプレーンの状態ストア(PostgreSQL)に保存します。この PostgreSQL は `ate-postgres` ノードプールで動く StatefulSet です。
  - golden snapshot: Cloud Storage に保存されます。
  - etcd にも Git にもないので、バックアップの対象が別に必要になります。
- **atespace の削除には順番があります。** cascade delete がまだないので、中の Actor、テンプレート、tag を先に消す必要があります。

**[根拠]** [kubectl-ate.md](https://github.com/agent-substrate/substrate/blob/main/docs/reference/kubectl-ate.md)、[api-guide.md](https://github.com/agent-substrate/substrate/blob/main/docs/reference/api-guide.md)、[architecture.md](https://github.com/agent-substrate/substrate/blob/main/docs/concepts/architecture.md)、[Agent Substrate のインフラストラクチャを設計する](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/design-substrate-infrastructure?hl=ja)

---

## 3. 要件: ActorTemplate を更新するためにやらなければいけないこと

§2 から、「エージェントのイメージを更新する」には **9 つの機能(F1–F9)** が必要だと分かります。これに **4 つの制約(N1–N4)** が加わります。§5 の打ち手と [ADR](adr/) は、この表を出発点にしています。

### 3.1 実現したい機能

| ID | 機能 | なぜ必要か | 根拠 |
|---|---|---|---|
| **F1** | 新しいイメージ(digest)を持つテンプレートを、**新しい名前で** ate-api に登録する | テンプレートは変更できず、image には digest が必須だから | §2.1, §2.2 |
| **F2** | 同じ内容を二重に登録しない(**冪等**)。再実行しても安全 | リトライ、再デプロイ、DR での作り直しが毎回起きるから | §2.2 |
| **F3** | **golden snapshot が ready になるのを待ち**、失敗したら検知して知らせる | 作成には実際の起動が伴い、時間がかかり失敗もありうるから | §2.3 |
| **F4** | ready になってから「**現行テンプレート名**」を切り替え、Actor を作る側に伝える | golden tag ができる前の Actor は cold boot するから。また利用側はテンプレート名を指定して Actor を作るから | §2.3, §2.4 |
| **F5** | 既存の Actor を新しいテンプレートへ**移行**する(SUSPENDED のものだけ) | 新テンプレートを作っても既存の Actor は自動では移らないから | §2.4 |
| **F6** | 前のバージョンへ**素早くロールバック**する | イメージに不具合があったときに golden snapshot を作り直す時間を省くため | §2.3 |
| **F7** | 古いテンプレートを**安全に片付ける**(使用中のものは消さない) | 削除すると golden tag も消え、そこから作った Actor が resume できなくなりうるから | §2.5 |
| **F8** | **Git を正**とし、Git からテンプレート一式を作り直せる | テンプレートは Postgres にしかなく、etcd や Git のバックアップでは戻らないから | §2.7 |
| **F9** | どの版が、いつ、どの変更(commit や PR)から入ったかを**追跡できる** | 監査と障害調査のため | — |

### 3.2 制約(非機能要件)

| ID | 制約 | 出どころ |
|---|---|---|
| **N1** | **CI にクラスタへの書き込み権限を渡さない**(k8s API にも ate-api にも) | GitOps を採用した理由である既存の運用方針(§0) |
| **N2** | GKE がサポートする範囲(upstream / GKE 版の Substrate)で実現する | 本体はインストーラと upgrade runbook で管理する前提(§0) |
| **N3** | 開発と運用のコストが見合う | チームの運用負荷 |
| **N4** | Substrate のアップグレードに追従できる | 本体のバージョンが上がるたびに API が変わりうるから |

### 3.3 このドキュメントで決めないこと

- **F5(既存 Actor の移行)を誰が実行するか**: アプリ、コントローラ、運用手順のどれが担うかは、アプリの設計に依存します。本ドキュメントでは仕組みとして移行できることだけを要件とし、担当は §8 の未決事項にします。
- Atespace と AccessPolicy の作り方と管理の担当(§8)。

---

## 4. 問2: 素直にやるとどうなるか、なぜ CI が書き込み権限を持つのか

### 4.1 素直な CI パイプライン

ドキュメントの手順を CI にそのまま並べると、次のようになります。

```yaml
# .github/workflows/deploy-agent.yaml(素直な方式。ポリシー違反になる例)
jobs:
  deploy:
    permissions: {contents: read, id-token: write}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: google-github-actions/auth@v2          # GitHub OIDC → Google Cloud(WIF)
        with:
          workload_identity_provider: ${{ vars.WIF_PROVIDER }}
          service_account: ${{ vars.DEPLOY_SA }}
      - uses: google-github-actions/get-gke-credentials@v2   # ← クラスタの kubeconfig を取得
        with: {cluster_name: substrate, location: asia-northeast1}
      - id: build
        uses: docker/build-push-action@v6
        with: {push: true, tags: "${{ vars.IMAGE }}:${{ github.sha }}"}
      - name: Render template
        run: |
          NAME="research-agent-${GITHUB_SHA::8}"
          DIGEST="${{ steps.build.outputs.digest }}"
          yq ".metadata.name = \"$NAME\" | .containers[0].image = \"${{ vars.IMAGE }}@$DIGEST\"" \
            agent/template.yaml > rendered.yaml
      - name: Create ActorTemplate                        # ← ここでクラスタに書き込む
        run: kubectl ate create actor-template -f rendered.yaml
      - name: Wait golden snapshot / smoke / migrate / GC
        run: ./scripts/post-deploy.sh                     # get -o json の監視、update actor --template など
```

### 4.2 なぜクラスタへの書き込み権限が必要になるのか

`kubectl ate create actor-template` が内部でしていることを順に追うと、CI に何が必要かが分かります。

```mermaid
sequenceDiagram
  participant CI as GitHub Actions
  participant GCP as Google Cloud IAM
  participant KAS as kube-apiserver
  participant API as ate-api-server Pod
  participant PG as PostgreSQL
  CI->>GCP: ① OIDC → WIF でアクセストークン取得
  CI->>KAS: ② get-gke-credentials で kubeconfig を作り、API サーバーに接続
  CI->>KAS: ③ ate-api-server の Pod を探す(pods get/list)
  CI->>KAS: ④ Pod への port-forward(pods/portforward create)
  CI->>API: ⑤ トンネル越しに gRPC CreateActorTemplate(bearer token)
  API->>API: ⑥ RPC を認証し、atespace ごとに認可(OpenFGA)
  API->>PG: ⑦ テンプレートを保存し、golden actor を起動
```

| 段階 | CI に要るもの | なぜポリシーに反するか |
|---|---|---|
| ①② | GKE クラスタの認証情報(`container.clusters.get` などの IAM と kubeconfig) | CI からクラスタの API サーバーに到達できる経路が生まれる |
| ③④ | k8s RBAC の `pods` get/list と **`pods/portforward` create**(`ate-system` 内) | port-forward は Pod のソケットに直接つながる強い権限。NetworkPolicy も迂回する |
| ⑤⑥ | ate-api の**書き込みロール**(atespace の editor 以上) | クラスタの状態(Postgres)を直接変更する権限そのもの |
| ⑦ | (結果として)ワーカー上で任意のイメージを起動させる力 | 「CI からクラスタ上でコードを動かせる」状態になる |

**[根拠]**

- kubectl-ate はデフォルトで `~/.kube/config` を読み、`ate-api-server` の Pod を見つけて、バックグラウンドで一時的に port-forward して gRPC で通信します。`--endpoint` でトンネルを使わず直接つなぐこともできます。トークンは `--token-file` で渡せ、デフォルトは k8s の ServiceAccount トークンです。 — [kubectl-ate.md](https://github.com/agent-substrate/substrate/blob/main/docs/reference/kubectl-ate.md)
- ate-api-server はすべての RPC を認証し、atespace ごとに組み込みの OpenFGA モデルで認可します。ユーザーや自動化には、グローバルまたは atespace 単位で owner / editor / viewer のロールが AccessPolicy で与えられます。 — [architecture.md](https://github.com/agent-substrate/substrate/blob/main/docs/concepts/architecture.md)
- port-forward には `pods/portforward` サブリソースへの `create` 権限が必要です。 — [OneUptime: RBAC for API server proxy endpoints](https://oneuptime.com/blog/post/2026-02-09-rbac-api-server-proxy-endpoints/view)。port-forward 権限を持つロールはコンテナとソケットレベルで通信でき、侵害されるとネットワークの制限を迂回されうるため、セキュリティ上の検出対象になっています。 — [KICS: RBAC Roles with Port-Forwarding Permission](https://docs.kics.io/2.1.2/queries/kubernetes-queries/38fa11ef-dbcc-4da8-9680-7e1fd855b6fb)
- `get-gke-credentials` は WIF などで認証した Google Cloud の認証情報から kubeconfig を生成し、以降の kubectl がそれを使います。 — [google-github-actions/get-gke-credentials](https://github.com/google-github-actions/get-gke-credentials)

#### 「`--endpoint` で LB を立てれば k8s の権限は要らないのでは?」

k8s RBAC(③④)は不要になります。しかし次の 2 点は残ります。

- **ate-api への到達経路**: ate-api を外部やランナーから見える場所に公開することになります。
- **ate-api の書き込みロール**: CI に editor ロールを渡す必要があります。

ate-api への書き込みは k8s の外であっても、**実質的にはクラスタの状態変更**です。この方法は権限を狭めるにはなりますが、「CI にクラスタへの書き込み権限を渡さない」というポリシーは満たせません。

### 4.3 では Config Sync に任せられないのか

任せられません。理由は Config Sync の仕組みにあります。

- Config Sync は、Git・OCI イメージ・Helm チャートを「正」として監視し、**クラスタの状態をそれに合わせ続ける**仕組みです。 — [Config Sync overview](https://docs.cloud.google.com/kubernetes-engine/config-sync/docs/overview)
- Config Sync が適用できるのは kube-apiserver が受け付けるオブジェクトだけです。オブジェクトは `apiVersion` と `kind` で識別されます。
- ActorTemplate には `apiVersion` も `kind` もなく、kube-apiserver の外(ate-api)にあります(§1)。

したがって **ActorTemplate を RootSync / RepoSync に置いても何も起きません**(`apiVersion` / `kind` がないので k8s オブジェクトとして解釈できず、同期エラーになるはずです(推測))。

> つまり問題の本質は **「Config Sync が届かない場所に、Git 管理したい状態がある」** ことです。
> 素直にやると、そのすき間を「CI からの push」で埋めることになり、ポリシーが崩れます。

---

## 5. 問3: 打ち手(代替案)

### 5.0 設計の原則: pull 型にする

```mermaid
flowchart LR
  subgraph CIZONE["CI(GitHub Actions)— クラスタ権限なし"]
    B[build] --> P[push to Artifact Registry]
    P --> PR["設定リポジトリに PR<br/>(digest を書き換え)"]
  end
  subgraph GIT["Git(設定リポジトリ)= 正"]
    CR["AgentTemplate CR など<br/>(k8s オブジェクトの形)"]
  end
  subgraph CLUSTER["GKE クラスタ"]
    CS[Config Sync] --> OBJ[k8s オブジェクト]
    CTRL["クラスタ内のコンポーネント<br/>(自分の SA で動く)"] --> API[ate-api-server]
    OBJ -.watch.-> CTRL
  end
  PR -->|レビューしてマージ| CR
  CR -->|pull| CS
```

| 誰が | どこに書き込むか |
|---|---|
| CI | **Artifact Registry**(イメージ)と **Git**(PR)だけ。クラスタの認証情報は持たない |
| Config Sync | Git の内容を k8s オブジェクトとして同期する(ここまでは普通の GitOps) |
| クラスタ内のコンポーネント | k8s オブジェクトを読み、**自分の ServiceAccount で** ate-api に書き込む |

案A と案B の違いは、この「クラスタ内のコンポーネント」を何にするかだけです。

#### 共通部分: CI 側のワークフロー(案A・B 共通)

```yaml
# .github/workflows/release-agent.yaml(クラスタ権限なし)
jobs:
  release:
    permissions: {contents: read, id-token: write}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: google-github-actions/auth@v2
        with:
          workload_identity_provider: ${{ vars.WIF_PROVIDER }}
          service_account: ${{ vars.AR_PUSH_SA }}     # Artifact Registry Writer だけを持つ SA
      - run: gcloud auth configure-docker asia-northeast1-docker.pkg.dev --quiet
      - id: build
        uses: docker/build-push-action@v6
        with: {push: true, tags: "${{ vars.IMAGE }}:${{ github.sha }}"}
      - name: Open PR to config repo
        env:
          GH_TOKEN: ${{ secrets.CONFIG_REPO_TOKEN }}  # 設定リポジトリに PR を出せるだけの GitHub App トークン
        run: |
          git clone "https://x-access-token:${GH_TOKEN}@github.com/ORG/cluster-config" cfg
          cd cfg && git checkout -b "bump/research-agent-${GITHUB_SHA::8}"
          yq -i '.spec.template.containers[0].image = "${{ vars.IMAGE }}@${{ steps.build.outputs.digest }}"' \
            agents/research/agenttemplate.yaml
          git commit -am "research-agent: ${GITHUB_SHA::8}" && git push -u origin HEAD
          gh pr create --fill
```

- CI の Google Cloud 上の権限は **Artifact Registry への push だけ**です。`get-gke-credentials` は使いません。
- Git への書き込み(PR の作成)はポリシーの範囲内です。dev 環境は自動マージ、prod は人間のレビュー、のように分けられます。

### 5.1 共通設計: Git の持ち方、命名、世代、切り替え

どの打ち手を選んでも共通になる設計です。詳しい比較と理由は ADR-0002 と ADR-0003 にあります。

#### Git には「今の姿」を 1 ファイルだけ置く。名前はデプロイ時に計算する

```
cluster-config/
  agents/
    research/agenttemplate.yaml   # エージェント 1 種類につき 1 ファイル。毎回上書きする。ファイル名は変えない
    coding/agenttemplate.yaml
```

| | Git | ate-api(Postgres) |
|---|---|---|
| 持つもの | 「今どうあるべきか」の 1 つだけ | 作ったバージョンの履歴 |
| 名前 | 固定(`agents/research/...`) | `research-3f9c2a1b`、`research-91aa07c2`、… |

Deployment(Git には 1 つ)と ReplicaSet(`pod-template-hash` 付きで増えていく)の関係と同じ考え方です。

#### テンプレート名は `<エージェント名>-<中身のハッシュ>` にする(→ [ADR-0002](adr/0002-actor-template-naming.md))

```bash
# 正規化してからハッシュを取る(キーの順序や空白の差でハッシュが変わらないようにする)
HASH=$(yq -o=json -I=0 'sort_keys(..)' agents/research/agenttemplate.yaml | sha256sum | cut -c1-8)
NAME="research-${HASH}"
```

- 中身が同じなら名前も同じになります。再実行しても「既にあればスキップ」で済みます(F2)。
- `git revert` で中身が前と同じに戻れば名前も前と同じになり、まだ残っている古いテンプレートをそのまま使えます(F6)。
- commit ハッシュは名前に入れず、CR の status やアノテーションに記録します(F9)。

#### 世代は「現行 + 直近 N 世代 + 使用中のもの」を残す(→ [ADR-0003](adr/0003-actor-template-retention.md))

- Git からファイルを消しても、ate-api 側のテンプレートは自動では消しません。
- 削除できるのは、次の 3 つをすべて満たすテンプレートだけです。
  1. 現行ではない
  2. 直近 N 世代(初期値は 3)より古い
  3. そのテンプレートを使っている Actor がいない
- 3 の判定方法を確かめるまでは、自動削除はしません。削除候補を表示するだけにします。

#### 切り替えの順番を守る(F3・F4)

```mermaid
sequenceDiagram
  participant G as Git(マージ)
  participant R as 反映役(コントローラ / Job)
  participant API as ate-api
  participant CM as 現行テンプレート名(status / ConfigMap)
  participant APP as Actor を作るアプリ
  G->>R: agenttemplate.yaml が変わる
  R->>R: NAME = research-<hash8>
  R->>API: 存在確認。なければ CreateActorTemplate
  R->>API: golden tag が ready になるまで待つ
  alt ready
    R->>CM: current = research-<hash8>
    APP->>CM: 読む
    APP->>API: CreateActor(template = current)
  else 失敗 / タイムアウト
    R->>CM: 変更しない(旧版のまま)。Ready=False を記録
  end
```

---

### 案A(推奨): 自前 CRD とコントローラ

#### 考え方

ActorTemplate の「k8s 版の影」となる CRD を自分で定義します。Config Sync はそれを同期し、コントローラが ate-api に反映します。

普通の k8s Operator と同じパターンです。外部システム(ここでは ate-api)を k8s の宣言的 API で包むという、よくあるやり方です。

#### CRD の例

```yaml
apiVersion: platform.example.com/v1alpha1
kind: AgentTemplate
metadata:
  name: research-agent
  namespace: agents                 # CR を置く k8s namespace(atespace とは別)
spec:
  atespace: research
  retainRevisions: 3                # 古いテンプレートを何世代残すか
  deletionPolicy: Retain            # CR が消えても ate-api 側は消さない
  template:                         # ActorTemplate 本体(protojson と同じ形)。metadata はコントローラが付ける
    sandboxConfig: {sandboxClass: SANDBOX_CLASS_MICROVM, configName: microvm}
    containers:
    - name: agent
      image: asia-northeast1-docker.pkg.dev/PROJECT/agents/research-agent@sha256:<digest>
      wakeupProbe: {httpGet: {port: 8080, path: /readyz}}
    workerSelector: {matchLabels: {workload: research}}
    snapshotsConfig: { ... }
    resources: {limits: {cpuMillicores: 2000, memoryBytes: 4294967296}}
status:                             # コントローラが書き込む
  currentTemplateName: research-agent-3f9c2a1b
  goldenTag: ...
  revisions:
  - {name: research-agent-3f9c2a1b, ready: true}
  - {name: research-agent-91aa07c2, ready: true}
  conditions:
  - {type: Ready, status: "True", reason: GoldenSnapshotReady}
```

#### Reconcile のロジック

1. `spec.template` を正規化してハッシュを取り、**テンプレート名 = `<CR名>-<hash8>`** にします。中身が同じなら名前も同じなので、何度実行しても結果が変わりません(冪等)。
2. ate-api に同じ名前のテンプレートがあるか確認します。なければ `CreateActorTemplate` を呼びます。あれば何もしません(テンプレートは変更不可なので、名前が同じなら中身も同じです)。
3. テンプレートの `status.goldenSnapshotStatus.goldenTag` を監視し、ready になったら `Ready=True` にします。失敗したら `Ready=False` とその理由を CR の status に書きます。
4. ready になってから初めて `status.currentTemplateName` を新しい名前に切り替えます。必要なら同じ値を ConfigMap(例: `research-agent-current`)にも書き出し、Actor を作るアプリがそれを読むようにします。§2.3 の「golden tag ができる前の Actor は cold boot する」問題を、ここで仕組みとして防ぎます。
5. 古いテンプレートの削除は `retainRevisions` に従います。ただし §2.5 の理由から、**最初は自動削除せず status に stale と表示するだけ**にしておくのが安全です。
6. CR が削除されたら、`deletionPolicy: Retain` の場合は ate-api 側を残します。finalizer で制御します。

#### 権限の設計

| 主体 | 持つ権限 |
|---|---|
| CI | Artifact Registry への push と、設定リポジトリへの PR の作成のみ |
| Config Sync | `AgentTemplate` CR の作成・更新(普通の GitOps の範囲) |
| コントローラの SA | k8s: 自分の CRD の読み取りと status の書き込み、ConfigMap の書き込み。ate-api: 対象 atespace の editor(AccessPolicy で付与) |

コントローラは `ate-system` と同じクラスタ内にいます。そのため `--endpoint` でクラスタ内の Service に直接つなげます。port-forward は不要です。

#### 長所と短所

- ✅ **ポリシーを完全に満たします。** クラスタに書き込むのはクラスタ内のコンポーネントだけです。
- ✅ **Git が完全に「正」になります。** クラスタを作り直しても、Config Sync が CR を同期すればコントローラが全テンプレートを作り直します。DR に強くなります。
- ✅ 状態が CR の status と conditions で見えます。`kubectl get agenttemplates` や Config Sync の同期状態から確認できます。
- ✅ golden tag の準備待ちと、現行テンプレート名の切り替えを、仕組みとして保証できます。
- ⚠️ コントローラを開発・運用する必要があります。kubebuilder と、upstream の gRPC クライアント(`ateapipb`)を使えば、数百行程度で書ける規模です(推測)。
- ⚠️ Substrate の API が変わったときに追従する必要があります。

---

### 案B(手早く始める): Config Sync で ConfigMap と Job を配る

#### 考え方

コントローラを書く代わりに、「テンプレートを 1 回作るだけの Job」を Git に置きます。Config Sync がそれを同期すると Job が実行され、`kubectl-ate` で ate-api に登録します。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: research-agent-3f9c2a1b
  namespace: ate-deployer
data:
  template.yaml: |
    metadata: {atespace: research, name: research-agent-3f9c2a1b}
    sandboxConfig: {sandboxClass: SANDBOX_CLASS_MICROVM, configName: microvm}
    containers:
    - name: agent
      image: asia-northeast1-docker.pkg.dev/PROJECT/agents/research-agent@sha256:<digest>
    # ...
---
apiVersion: batch/v1
kind: Job
metadata:
  name: create-research-agent-3f9c2a1b          # ハッシュを含めた名前(Job は作成後に変更できないため)
  namespace: ate-deployer
  annotations:
    config.kubernetes.io/depends-on: /namespaces/ate-deployer/ConfigMap/research-agent-3f9c2a1b
spec:
  backoffLimit: 3
  # ttlSecondsAfterFinished は付けない(後述)
  template:
    spec:
      serviceAccountName: ate-deployer
      restartPolicy: Never
      containers:
      - name: create
        image: asia-northeast1-docker.pkg.dev/PROJECT/tools/kubectl-ate@sha256:<digest>   # kubectl-ate を入れた自作イメージ
        command: ["/bin/sh", "-c"]
        args:
        - |
          set -eu
          EP="ate-api-server.ate-system.svc:<PORT>"     # 実際の Service と port は要確認
          if kubectl-ate --endpoint "$EP" get actor-template research-agent-3f9c2a1b -a research >/dev/null 2>&1; then
            echo "already exists"; exit 0             # 冪等にする
          fi
          kubectl-ate --endpoint "$EP" create actor-template -f /tpl/template.yaml
        volumeMounts: [{name: tpl, mountPath: /tpl}]
      volumes:
      - name: tpl
        configMap: {name: research-agent-3f9c2a1b}
```

**[根拠]**

- `config.kubernetes.io/depends-on` を付けると、Config Sync は指定した順に適用し、さらに依存先が reconcile 済みであることを確認してから依存元を適用します。ただし依存関係にあるオブジェクトは同じ RootSync / RepoSync で管理されている必要があります。 — [Declare dependencies between resource objects](https://docs.cloud.google.com/kubernetes-engine/config-sync/docs/how-to/declare-resource-dependency)
- kubectl-ate は `--endpoint` で直接つなげ、トークンのデフォルトは k8s の ServiceAccount トークンです。 — [kubectl-ate.md](https://github.com/agent-substrate/substrate/blob/main/docs/reference/kubectl-ate.md)

#### 注意点

- **`ttlSecondsAfterFinished` を付けてはいけません。** Job が自動削除されると、Config Sync はそれを「ずれ」とみなして Job を再作成し、また実行してしまいます(推測。Config Sync の drift 修正の挙動から)。冪等チェックがあるので壊れはしませんが、無駄な実行が繰り返されます。
- **Job を Git から消しても、テンプレートは消えません。** 削除や世代管理は別の手段で行う必要があります。
- **golden tag の準備待ちを仕組みにしにくいです。** 現行テンプレート名の切り替え(アプリが読む ConfigMap など)を、Job の完了と連動させる方法を自分で用意する必要があります。
- **状態が見えにくいです。** 失敗は Job のログを見に行くしかありません。

#### 長所と短所

- ✅ ポリシーは満たします。書き込むのはクラスタ内の Job です。
- ✅ コードをほとんど書かずに始められます。
- ⚠️ 冪等性、世代管理、切り替え、可観測性がどれも弱いです。**PoC と初期の段階向け**で、本番運用が長くなるなら案A へ移ることを勧めます。

---

### 案C(参考): ActorTemplate が CRD になっているフォークを使う

kagent のドキュメントは、WorkerPool と ActorTemplate が k8s の CRD なので、他のリソースと同じ GitOps の流れで設定とバージョン管理ができる、と書いています。 — [kagent: Agent Substrate](https://kagent.dev/docs/kagent/concepts/agent-substrate/)

ただし、solo.io の解説記事は、前提条件を **「kagent がフォークした Substrate」** としています。 — [solo.io: kagent + Agent Substrate 101](https://www.solo.io/blog/kagent-3-agent-substrate-a-101-installation-configuration-guide)

- upstream と GKE 版では、ActorTemplate は CRD ではありません(§1)。
- このため、GKE のインストーラやサポートの範囲で使うなら採用できません。
- 今後 upstream が同じ方向(ActorTemplate の CRD 化)に進む可能性はあるので、upstream の動向は追っておく価値があります(推測)。もしそうなれば、案A のコントローラは不要になり、Config Sync だけで完結します。

---

### 案D(比較用・非推奨): CI の権限を最小にして直接書く

`--endpoint` を内部 LB に向け、CI には「ate-api の特定 atespace の editor」だけを与える方式です。k8s RBAC と port-forward の権限は不要になります。

ただし §4.2 のとおり、**ate-api への書き込みは実質的にクラスタの状態変更**です。ポリシーは満たせません。比較のために載せています。

---

### 5.2 比較(要件の充足)

§3 の要件ごとに、各案がどこまで満たせるかをまとめました。「素直な方式」は §4 の CI から直接書く方式です。

| 要件 | 素直な方式 | **案A: CRD とコントローラ** | 案B: ConfigMap と Job | 案C: kagent フォーク | 案D: 最小権限で直接書く |
|---|---|---|---|---|---|
| F1 新しい名前で登録 | ◯ | ◯ | ◯ | ◯ | ◯ |
| F2 冪等 | ◯(スクリプトで作る) | ◯(名前がハッシュ) | △(存在チェックのスクリプト) | ◯ | ◯(スクリプトで作る) |
| F3 golden tag の準備待ちと失敗の検知 | ◯(CI が待つ) | ◯(status / conditions) | △(Job 内で待てるが、失敗は Job のログを見るしかない) | ? | ◯(CI が待つ) |
| F4 現行名の切り替えと伝達 | △(CI がクラスタ内の ConfigMap を書くことになる) | ◯ | △(※1) | ? | △ |
| F5 既存 Actor の移行 | △(スクリプト) | △(組み込めるが、担当は未決) | ✕ | ? | △ |
| F6 素早いロールバック | ◯ | ◯ | △(※2) | ◯ | ◯ |
| F7 安全な世代管理 | △(スクリプト) | ◯(ポリシーとして実装) | ✕ | ? | △ |
| F8 Git から作り直せる | △(CI の再実行が必要) | ◯(コントローラが自動で作り直す) | ◯(Git に残っている版は Job が再実行される) | ◯ | △ |
| F9 追跡できる | ◯(CI のログ) | ◯(status / アノテーション) | △ | ◯ | ◯ |
| **N1 CI にクラスタ書き込み権限なし** | **✕** | **◯** | **◯** | **◯** | **✕** |
| N2 GKE のサポート範囲 | ◯ | ◯(自前部分は自己責任) | ◯ | ✕ | ◯ |
| N3 開発・運用コスト | 小 | 中 | 小 | 小(ただしフォークの運用) | 小 |
| N4 アップグレードへの追従 | ◯(CLI だけ) | △(gRPC クライアントの追従) | ◯(CLI だけ) | ✕(フォークの追従) | ◯ |

- ※1: 現行名を書く ConfigMap を Job が更新する場合、その ConfigMap を Git(Config Sync)で管理すると、Config Sync と書き合いになります。Git の管理から外す必要があります。
- ※2: revert すると古い Job と同じ名前・同じ中身の Job が再び同期されます。存在チェックでスキップはできますが、切り替えを含む全体の流れを作り込む必要があります。

---

## 6. 意思決定(ADR)

論点ごとに ADR を分けました。各 ADR は §3 の要件を課題として引き継いでいます。

| ADR | 論点 | 決定 |
|---|---|---|
| [ADR-0001](adr/0001-actor-template-reflection-method.md) | 反映方式。**CI がクラスタへの書き込み権限を持つか** | **持たない**。案A(自前 CRD とコントローラ)を採用し、案B は PoC の間だけ暫定で使う |
| [ADR-0002](adr/0002-actor-template-naming.md) | テンプレートの命名(Git のファイル名を変えるか、v2 / commit ハッシュ / 中身のハッシュ) | Git のファイルは固定。テンプレート名は `<エージェント名>-<中身のハッシュ8桁>`。commit はメタデータとして記録する |
| [ADR-0003](adr/0003-actor-template-retention.md) | 世代の保持と削除(全部残す / 1 つだけ / N 世代) | 現行 + 直近 N 世代 + 使用中のものを残す。自動削除は使用中の判定方法を確かめるまで行わない |

未決の論点(別の ADR にする候補):

- F5 の移行を誰が担当するか(アプリ / コントローラ / 運用手順)
- Atespace と AccessPolicy をどう管理するか(コントローラで作るか、運用手順で作るか)
- prod への昇格の流れ(dev は自動マージ、prod は承認、など)

## 7. 推奨の進め方

1. **Phase 0(PoC)**: 案B で「Config Sync → Job → ate-api」の経路が通るか確かめます。同時に §8 の未確認事項を潰します。
2. **Phase 1**: 案A のコントローラを作って置き換えます。最初は `retainRevisions` による自動削除を無効にし、`currentTemplateName` の切り替えまでを実装します。
3. **Phase 2**: 世代管理(使用中の Actor がいないことを確認してから削除)と、サスペンド中の Actor の付け替えをどうするか決めます。付け替えはアプリ側の都合が大きいので、コントローラではなくアプリの責務にする選択肢もあります。

---

## 8. 未確認事項(PoC で確認すること)

| # | 確認すること | 理由 |
|---|---|---|
| 1 | クラスタ内の ServiceAccount トークンで ate-api に認証できるか。そのときの主体名(principal)は何になるか | kubectl-ate のデフォルトは SA トークンですが、ate-api 側の認証の詳細は文書化されていません |
| 2 | AccessPolicy(OpenFGA)の作り方と、`CreateActorTemplate` に必要な最小ロール(editor で足りるか) | architecture.md はロールの種類を説明していますが、RPC ごとに必要なロールは書かれていません |
| 3 | ate-api-server の Service 名と gRPC の port | ドキュメントに記載がありません |
| 4 | テンプレート作成から golden tag が ready になるまでの時間と、失敗時の status の形 | コントローラの待ち時間やタイムアウトの設計に必要です |
| 5 | 同じ名前で作成したときのエラーコード(AlreadyExists 相当か) | 冪等性の判定に必要です |
| 6 | Atespace をどう作り、誰が管理するか | 案A のコントローラで作るか、運用手順で作るかを決める必要があります |
| 7 | kubectl-ate のバージョンと Substrate 本体のバージョンの互換性 | アップグレード時にツール側のイメージも更新が要るか確認します |
| 8 | テンプレート名の長さと使える文字の制限 | ADR-0002 の `<エージェント名>-<hash8>` が収まるか確認します |
| 9 | ある Actor がどのテンプレートを使っているかを API で取得できるか(`get actors -o json` にテンプレート名が出るか) | ADR-0003 で自動削除を有効にする前提条件です |
| 10 | Actor が cold boot や revert をするときに、元のテンプレートが残っている必要があるか | ADR-0003 の「使用中」の定義(suspend 済みの Actor も含めるか)が変わります |

---

## 9. 参考文献

**一次情報(Google Cloud / upstream)**

- Google Cloud — [About Agent Substrate](https://docs.cloud.google.com/kubernetes-engine/ai-ml/about-agent-substrate?hl=en)
- Google Cloud — [Install Agent Substrate on GKE](https://docs.cloud.google.com/kubernetes-engine/ai-ml/install-overview-substrate?hl=en)
- Google Cloud — [Agent Substrate のインフラストラクチャを設計する](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/design-substrate-infrastructure?hl=ja)
- upstream — [agent-substrate/substrate](https://github.com/agent-substrate/substrate)
- upstream — [docs/reference/api-guide.md](https://github.com/agent-substrate/substrate/blob/main/docs/reference/api-guide.md) / [docs/api-guide.md(raw)](https://raw.githubusercontent.com/agent-substrate/substrate/main/docs/api-guide.md)
- upstream — [docs/reference/kubectl-ate.md](https://github.com/agent-substrate/substrate/blob/main/docs/reference/kubectl-ate.md)
- upstream — [docs/concepts/architecture.md](https://github.com/agent-substrate/substrate/blob/main/docs/concepts/architecture.md)
- GKE 向けツール — [ai-on-gke/substrate-gke](https://github.com/ai-on-gke/substrate-gke)

**Config Sync / GitHub Actions / RBAC**

- Google Cloud — [Config Sync overview](https://docs.cloud.google.com/kubernetes-engine/config-sync/docs/overview)
- Google Cloud — [Declare dependencies between resource objects](https://docs.cloud.google.com/kubernetes-engine/config-sync/docs/how-to/declare-resource-dependency)
- [google-github-actions/get-gke-credentials](https://github.com/google-github-actions/get-gke-credentials) / [google-github-actions/auth](https://github.com/google-github-actions/auth)
- [OneUptime: How to Use RBAC to Control Access to Kubernetes API Server Proxy Endpoints](https://oneuptime.com/blog/post/2026-02-09-rbac-api-server-proxy-endpoints/view)
- [KICS: RBAC Roles with Port-Forwarding Permission](https://docs.kics.io/2.1.2/queries/kubernetes-queries/38fa11ef-dbcc-4da8-9680-7e1fd855b6fb)

**参考(フォーク / 周辺エコシステム)**

- [kagent: Agent Substrate](https://kagent.dev/docs/kagent/concepts/agent-substrate/)
- [solo.io: kagent + Agent Substrate 101](https://www.solo.io/blog/kagent-3-agent-substrate-a-101-installation-configuration-guide)
- [DEV: An overview of Agent Substrate](https://dev.to/yosshi_/an-overview-of-agent-substrate-501d)(二次情報。ActorTemplate と Atespace を Substrate API と DB の管理対象として整理している)
