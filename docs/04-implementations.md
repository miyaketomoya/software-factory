# 04. 実装：事例とOSS/製品カタログ

> 数字は特記なき限り各社の自己申告です。独立検証されたベンチマークは現時点でほぼ存在しません（→ [05-critiques](05-critiques.md)）。

## A. 代表的な事例（Case Studies）

### StrongDM AI — 「人間はコードを書かない・読まない」
- **公開**：2026-02-06「Software Factories And The Agentic Moment」（Justin McCarthy）
- **体制**：3人のエンジニア。人間は仕様を設計し、テストシナリオを選び、スコアを見る。コードは書かず、レビューもしない。
- **憲章**：コードは人間が書いてはならない／人間がレビューしてはならない。
- **目安**：エンジニア1人あたり1日1,000ドル以上のトークンを使っていなければ、改善の余地がある、という挑発的な基準を提示。
- **技術**：Holdout Scenarios、Digital Twin Universe、Shift Work、Pyramid Summaries、Gene Transfusion、Semport、Filesystem as Context
- **OSS**：[strongdm/attractor](https://github.com/strongdm/attractor)（非対話型コーディングエージェントの NLSpec。Apache-2.0。コード自体ではなく「自分のAttractorを作るための仕様」）、[strongdm/cxdb](https://github.com/strongdm/cxdb)
- **その後**：2026-03-05 に Delinea が買収完了。
- **リンク**：https://factory.strongdm.ai/ ／ 解説：[Simon Willison](https://simonwillison.net/2026/Feb/7/software-factory/)、[Stanford CodeX の論考](https://law.stanford.edu/?p=557739)

### OpenAI Frontier（Ryan Lopopolo）— Harness Engineering
- **公開**：2026-02-11「Harness engineering: leveraging Codex in an agent-first world」
- **規模**：100万行超のコードベースを、人間が書いたコード0行・マージ前の人間レビューなしで運用（本人談、Latent Space ポッドキャスト）
- **原則**：Humans steer, agents execute。実装はもはや希少資源ではない。品質を可読化し強制可能にする。正しいコンテキストを正しいタイミングで渡す。
- **OSS**：**Symphony**（Elixir 製のオーケストレーター。「信頼できる環境向けの控えめなエンジニアリングプレビュー」と位置付け、当初はLinear連携のみ）
- **リンク**：https://latent.space/p/harness-eng

### Cloudflare / Astro — OSSメンテナンスのファクトリー
- **目的**：OSSメンテナーの燃え尽き対策として Issue を自動で直す
- **構成**：Reproduce → Diagnose → Verify → Fix を隔離サブエージェントで実行、GitHub Actions（`triagebot-action`）、ラベル駆動のステートマシン、pkg.pr.new でプレビュー公開、Workers AI でトリアージ用・検証用の別モデル
- **人間ゲート**：報告者がプレビューで修正を確認してからPR作成
- **成果**：オープンIssueが200超→約30（85%減）。放置Issueの自動クローズではなく修正で達成
- **派生**：Flue（オープンなランタイム）
- **リンク**：https://blog.cloudflare.com/astro-issue-triage/

### Warp — 自社開発をファクトリーで
- 4つのエージェント役割（triage / spec / implementation / reviewer）を GitHub ラベルのステートマシンで接続
- [build.warp.dev](https://build.warp.dev) でエージェントの作業をリアルタイム公開
- **OSS**：[warpdotdev/oz-for-oss](https://github.com/warpdotdev/oz-for-oss)
- **ドキュメント**：https://docs.warp.dev/platform/software-factory.md

### Spotify — Xirp（ベンダー中立のエージェント開発環境）
- 2026-08-10 公開ベータ。Claude Code / Gemini CLI / Codex のセッションを横断管理する macOS アプリ
- 社内で1,300人以上のエンジニアが36,000以上のセッションで利用（Spotify 発表）
- Portal（Backstage）と接続し、サービスのオーナー・依存・設計判断・ドキュメントを文脈として注入
- 主眼：モデルロックイン回避＋組織コンテキスト＋並列オーケストレーション
- **リンク**：https://portal.spotify.com/blog/introducing-xirp

### Vercel — AI SDK チームのファクトリー
- Issue分類から始め、専門エージェントを追加。最初はローカルCLI、のちにマネージド基盤へ移行
- AI Gateway（モデルルーティング/フォールバック）、Sandbox、GitHub Tools、Vercel Connect（資格情報）
- 実装選択肢として AI SDK / eve（Foreman パイプライン）/ Mastra を提示
- **リンク**：https://vercel.com/docs/agent-resources/software-factory

### Augment Code
- IDE/CLI の対話型エージェントと既存のAIコードレビューから出発し、チーム単位のデリバリーへ
- 教訓：ライフサイクルの順番ではなく**ボトルネックを追って**自動化する
- **リンク**：https://augmentcode.com/blog/beyond-ai-coding-agents-how-we-built-augments-software-factory

### LaunchDarkly — 「AIソフトウェアファクトリーは必ずしも工場の形をしていない」
- AI SDLCのループを閉じる取り組みの連載。フィーチャーフラグとの組み合わせ
- **リンク**：https://launchdarkly.com/blog/why-ai-software-factories-wont-always-look-like-factories/

### HumanLayer — Lights-off を試して戻ってきた事例
- 人間レビューなしのファクトリーを試し、障害・ユーザーの不満・高コストな書き直しを経験
- 結論：計画ループに人間を残し、縦切り＋小さなレビューで2〜3倍の速度向上を狙うのが現実的
- **リンク**：https://github.com/humanlayer/advanced-context-engineering-for-coding-agents/blob/main/wsff.md

---

## B. OSS カタログ

| 名前 | 種別 | 概要 | リンク |
|---|---|---|---|
| **Attractor** (StrongDM) | 仕様（NLSpec） | 非対話型コーディングエージェントの仕様。自分で実装する前提 | https://github.com/strongdm/attractor |
| Attractor 実装群 | 実装 | Rust（Graphviz DOTでワークフロー、人間承認ゲート、Daytona VM）、PHP/Tcl、streamweave-attractor（Rust）など多数 | https://factory.strongdm.ai/products/attractor |
| obra/attractor | 仕様フォーク | Jesse Vincent による NLSpec | https://github.com/obra/attractor |
| **CXDB** (StrongDM) | コンテキストストア | エージェント用のブランチ可能な会話/ツール出力ストア | https://github.com/strongdm/cxdb |
| **Gas Town** (Steve Yegge) | オーケストレーター | Go製。Mayor / Polecats / Refinery / Witness / Deacon などの役割で20〜30エージェントを並列運用。tmux、Beads、Dolt | https://github.com/steveyegge/gastown |
| **Beads** | タスク/メモリ | コーディングエージェント用のメモリ | https://github.com/gastownhall/beads |
| **Symphony** (OpenAI) | オーケストレーター | Elixir製、Codex/Linear連携、エンジニアリングプレビュー | （OpenAI公開リポジトリ） |
| **oz-for-oss** (Warp) | ファクトリー一式 | GitHubホストのリポジトリ向けデプロイ可能なファクトリー | https://github.com/warpdotdev/oz-for-oss |
| **Mastra Factory** | ファクトリー一式 | 永続エージェント、ワークスペース、Issue受付、計画、実装、PRレビューを持つWebアプリ。GitHub / Linear / Slack 連携、フェーズごとのルール | https://mastra.ai |
| **triagebot-action / Flue** (Cloudflare/Astro) | ワークフロー/ランタイム | Issue修正パイプライン | https://blog.cloudflare.com/astro-issue-triage/ |
| owainlewis/factory | 最小実装 | Source / Trigger など4概念だけの小さなファクトリー | https://github.com/owainlewis/factory |
| Superpowers (Jesse Vincent) | スキル集 | エージェントの作業手順をスキルとして体系化。StrongDM が「他にもファクトリーを作っている人たち」の一つとして挙げている | https://github.com/obra/superpowers |
| eve-software-factory-template (Vercel) | テンプレート | ワンクリックデプロイ用テンプレート | https://vercel.com/kb/guide/eve-software-factory |

## C. 商用プロダクト

| 名前 | 位置付け | リンク |
|---|---|---|
| Factory.ai（Droids / Factory 2.0） | 自己改善するSDLCシステム。SaaS / ハイブリッド / オンプレ / エアギャップ。モデル非依存 | https://factory.ai |
| Devin (Cognition) | 自律型ソフトウェアエンジニア | https://cognition.com |
| 8090 | 規制業界向けAIネイティブ・ソフトウェアファクトリー | https://8090.ai |
| Buildful（旧FactoryKit, Hashnode運営元） | リポジトリごとにテスト済みPRを提供 | https://buildful.ai |
| Gas Town by Kilo | Gas Town のクラウドホスト版 | https://sdtimes.com/softwaredev/gas-town-by-kilo-multi-agent-orchestrator-now-available/ |
| Augment Cosmos | エージェントによるチームデリバリー | https://www.augmentcode.com |
| Qodo | ファクトリーの品質レイヤー（レビュー/検証） | https://www.qodo.ai |
| CodeRabbit / Greptile | AI PRレビュー（下流のボトルネックを担う） | — |
| Spotify Xirp | ベンダー中立のエージェント開発環境（ベータ） | https://xirp.spotify.com |

## D. 自分で作るか、買うか

Hashnode のまとめでは、大きく2通り：

1. **Build**：コーディングエージェント（Claude Code / Codex / Gemini CLI 等）＋ GitHub Actions ＋ ラベルのステートマシン ＋ サンドボックスで自作（Cloudflare、Warp型）
2. **Buy**：サンドボックス・資格情報管理・検証を提供するプラットフォームを買う（Factory、Devin、8090、Buildful 等）

中間として、OSSのファクトリー一式（Mastra Factory、oz-for-oss）をフォークして自社ルールを載せる道もある。
