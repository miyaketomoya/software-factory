# 01. 「ソフトウェアファクトリー」の系譜

「ソフトウェアファクトリー」は2026年に生まれた言葉ではありません。約60年の間に少なくとも4回、意味を変えて登場しています。

## 第1波：工業化のメタファー（1968–1990年代）

| 年 | 出来事 |
|---|---|
| 1968 | R. W. Bemer が General Electric に「software factory」構築を提案するポジションペーパーを書く。同年10月、NATOソフトウェア工学会議（ガルミッシュ）で M. D. McIlroy（ベル研）が部品の大量生産によるソフトウェア製造を論じる |
| 1969 | **日立**が「ソフトウェア工場（Software Works）」を設立。実在の組織にこのラベルを付けた最初の例とされる |
| 1970–80年代 | 東芝・NEC・富士通も工場型のソフトウェア開発組織を運営 |
| 1989–1991 | MITの Michael Cusumano が *IEEE Software*（1989）と著書 *Japan's Software Factories*（1991）で日本の取り組みを体系的に記録 |

**キーワード**：標準化、再利用、工程管理、品質管理。「人間の作業を工場のように管理する」発想。

## 第2波：モデル駆動・プロダクトライン（2000年代）

| 年 | 出来事 |
|---|---|
| 2004 | Microsoft の Jack Greenfield / Keith Short が書籍 *Software Factories* を出版。DSL・モデル駆動・ソフトウェアプロダクトラインを組み合わせ、Visual Studio のツール群へ |

**キーワード**：DSL、コード生成、テンプレート、プロダクトライン。「生成器で部品を作る」発想。2026年の議論はこの「生成」を LLM に置き換えたとも言える。

## 第3波：DevSecOps の組織単位（2010年代後半–2025）

| 年 | 出来事 |
|---|---|
| 2017〜 | 米空軍 **Kessel Run**、**Platform One** など、国防総省内に「ソフトウェアファクトリー」と称する組織が多数誕生 |
| 2024-10 | 国防総省 *Enterprise DevSecOps Fundamentals* が、ソフトウェアファクトリーを「人・ツール・プロセスの集合で、継続的な価値提供を可能にするもの」と定義 |
| 2025-03 | 国防総省 *State of DevSecOps* が、本番にコードを届けるソフトウェアファクトリーを50以上カウント |

**キーワード**：CI/CD、コンプライアンス、ATO（運用認可）。VMware などもこの意味で使う。人間が書いたコードを、厳格な統制下で継続的に届ける仕組み。

## 第4波：エージェンティック・ソフトウェアファクトリー（2025後半–現在）

| 時期 | 出来事 |
|---|---|
| 2025-07 | StrongDM が AI Lab を設立（後の Software Factory の出発点） |
| 2025-10 | Steve Yegge がエージェント用タスク管理/メモリ「Beads」を公開 |
| 2026-01-01 | Yegge が多エージェントオーケストレーター **Gas Town** をOSS公開 |
| 2026-01-23 | **Dan Shapiro**（Glowforge CEO）が「The Five Levels: from Spicy Autocomplete to the Software Factory」を公開。数日後 Simon Willison が紹介し、最上位を「Dark Factory」と呼ぶ流れが定着 |
| 2026-02-06 | **StrongDM AI**「Software Factories And The Agentic Moment」。3人のエンジニアが、人間がコードを書かず・レビューもしない体制を宣言。Attractor（NLSpec）を公開 |
| 2026-02-07 | Simon Willison が StrongDM の取り組みを詳説し、大きく拡散 |
| 2026-02-11 | **OpenAI** の Ryan Lopopolo が「Harness engineering: leveraging Codex in an agent-first world」を公開。後に Symphony（オーケストレーター）もOSS化 |
| 2026-03-05 | Delinea が StrongDM の買収を完了 |
| 2026-05 | Gas Town のクラウド版（Kilo）が登場 |
| 2026-06-15 | **Factory.ai**「Factory 2.0: From coding agents to software factories」 |
| 2026-06 | AI Engineer World's Fair 2026 でソフトウェアファクトリーが中心テーマの一つに |
| 2026-07 | Addy Osmani「Software Factories, Light and Dark」 |
| 2026-08 | Spotify が **Xirp** を公開ベータ化。Vercel AI SDKチーム、Warp などが自社ファクトリーを公開 |
| 2026-09 | Augment「How we built Augment's Software Factory」、**Gartner**「Innovation Insight: AI Software Factories」（2026-09-17） |
| 2026-10 | Mastra が自社ファクトリー（Mastra Factory）をOSSで公開。Qodo が「品質レイヤー」視点のファクトリー論 |
| 2026-11 | The New Stack「エンジニアはプロセスエンジニアになる」など、職能変化の議論へ |

**キーワード**：自律エージェント、仕様駆動、検証ハーネス、人間のゲート、トークン経済。

## 4つの波に共通するもの / 異なるもの

| | 第1波 | 第2波 | 第3波 | 第4波 |
|---|---|---|---|---|
| 「工場」で自動化する対象 | 管理・工程 | コード生成 | ビルド・デプロイ | **実装・テスト・レビューの大部分** |
| 人間の主な仕事 | 実装 | モデリング | 実装 | **仕様・検証設計・ゲート判断** |
| ボトルネック | 人月 | DSLの表現力 | 承認・統制 | **検証とレビュー** |

> **注意**：NVIDIA などが言う「AI Factory」は、AIモデルを動かすデータセンター/計算基盤のことで、このリポジトリで扱うソフトウェアファクトリーとは別物です。

## 参考

- Augment Code, "What Is a Software Factory? The Agentic Operating Model, Defined" — https://www.augmentcode.com/guides/what-is-a-software-factory
- Wikipedia, "Software factory" — https://en.wikipedia.org/wiki/Software_factory
- HumanLayer, 2022年時点のソフトウェアファクトリーから説き起こす論考 — https://github.com/humanlayer/advanced-context-engineering-for-coding-agents/blob/main/wsff.md
- DoD DevSecOps Reference Design — https://dodcio.defense.gov/Portals/0/Documents/Library/DevSecOpsReferenceDesign.pdf
