# 用語集

| 用語 | 意味 |
|---|---|
| **Software Factory / AI Software Factory / Agentic Software Factory** | エージェントがIntakeから本番観測までを回し、人間が意図・仕様・検証・ゲートを所有するデリバリー運用モデル |
| **Dark Factory / Lights-off Factory** | 人間がコードを書かず読まないファクトリー。FANUCの無人工場に由来。Shapiro のレベル5 |
| **Light（Lit）Factory** | エージェントが大半を作るが、人間が上流の判断と高リスク箇所のレビューを担うファクトリー |
| **Spicy Autocomplete** | Shapiro のレベル0。Copilot的な補完やChatGPTからのコピペ |
| **Harness** | エージェントのループを包む環境：サンドボックス、ツール、記憶、完了条件のゲート |
| **Harness Engineering** | エージェントが確実に仕事を終えられるよう、コンテキスト・ツール・制約・フィードバックを設計する実践。OpenAI の Ryan Lopopolo が提唱 |
| **Loop Engineering** | 1エージェントの「文脈収集→行動→確認」ループを設計すること |
| **Context Engineering** | エージェントに渡す文脈（指示、コード、ドキュメント、記憶）を設計すること |
| **Non-interactive development** | 人間と対話せず、仕様とシナリオでエージェントを駆動して収束させる開発（StrongDM） |
| **NLSpec** | Natural Language Spec。人間が読め、エージェントが直接実装・検証に使える自然言語仕様（StrongDM Attractor） |
| **Seed / Validation / Feedback Loop** | StrongDM の3原則：種となる仕様、検証、フィードバックループ |
| **Scenario / Holdout Scenario** | エンドツーエンドのユーザーストーリー的な検証。エージェントから隠して評価に使う |
| **Satisfaction** | 合否ではなく、シナリオ群をどれだけ満たすかの確率的指標（StrongDM） |
| **Digital Twin Universe (DTU)** | 外部SaaS（Okta, Jira, Slack 等）の振る舞いをインメモリで複製したテスト環境 |
| **Gene Transfusion** | 別のコードベースや世代から構造・パターンを制御された形で移植する技法 |
| **Semport** | Semantic port / import。意味を保った移植 |
| **Pyramid Summaries** | 複数解像度の要約でコンテキストを管理する技法 |
| **Shift Work** | 対話型と非対話型の作業を分け、エージェントの稼働時間を延ばす考え方 |
| **Attractor** | StrongDM の非対話型コーディングエージェント（仕様として公開） |
| **CXDB** | StrongDM のエージェント用コンテキストストア |
| **Gas Town** | Steve Yegge の多エージェントオーケストレーター。Mayor（統括）、Polecats（作業者）、Refinery（成果物の検査・統合）、Witness、Deacon などの役割 |
| **Beads** | エージェント用のタスク/メモリ管理 |
| **Nondeterministic Idempotence** | Gas Town の考え方。非決定的なエージェントでも、投げ直し続ければ同じ完了状態に到達する |
| **Symphony** | OpenAI の Codex 用オーケストレーター |
| **Xirp** | Spotify のベンダー中立エージェント開発環境 |
| **Back pressure** | 自律度を検証能力以下に抑える原則 |
| **Comprehension Debt（理解負債）** | 生成が理解を上回り、チームがシステムを理解できなくなる負債 |
| **Vertical Slice** | 層ではなく端から端まで薄く作る単位。レビューしやすい |
| **Outer Loop / Inner Loop** | 人間が担う判断・承認のループ / エージェントが回す実装・検証のループ |
| **AI Factory（別物）** | NVIDIA 等が言う、AIを動かすデータセンター/計算基盤。ソフトウェアファクトリーとは無関係 |
