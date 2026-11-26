# 05. 批判・懐疑論・未解決問題

ソフトウェアファクトリーは2026年最大級のバズワードですが、反論も同じくらい活発です。導入を検討するなら、こちらを先に読む価値があります。

## 1. エビデンスが薄い
- チケット→マージ済みPRの信頼性を測る公開ベンチマークは存在せず、初回マージ率を公表するベンダーもない（Hashnode）。
- LinearB の2026年中間ベンチマーク（270万PR）では、エージェントが作ったPRのマージ率は弱い組織で37%、強い組織で79%。AIレビューのカバー率も8%〜57%とばらつく（Dev Interrupted 経由）。
- METR の2025年RCTでは、慣れたリポジトリで作業する熟練OSS開発者がAI利用で約19%遅くなり、本人たちは速くなったと感じていた（知覚ギャップ）。2026年2月に更新研究が出ており、単純な結論にはならない。

## 2. ボトルネックはレビューに移っただけ
- エージェントは人間がレビューできるより速くPRを生む（PostHog、HumanLayer、Hashnode）。
- AIレビューで加速しても、レビューはまだボトルネック。
- 産出が10倍になってもエラー率が半分にしかならなければ、出荷されるバグは5倍になる（Armin Ronacher / Mario Zechner らの懐疑論の整理）。

## 3. 理解負債（Comprehension Debt）
- 人がコードを読まなくなれば、ソフトウェアを理解しなくなる（Osmani）。
- エージェントが解けない問題に当たったとき、エンジニアは読んでこなかったコードを掘ることになる。HumanLayer はこれで障害と高コストな書き直しを経験した。
- 生成が理解を上回ると、AI出力を確実にレビューできるシニアエンジニアがボトルネックになる。

## 4. モデルは「保守性」で訓練されていない
- 強化学習の報酬は主にテスト通過。保守しにくいコードを罰する仕組みがない（HumanLayer）。
- 悪いアーキテクチャのコストは数週間〜数か月後に現れるので、学習の報酬信号として遅すぎる。現在のベンチマークも保守性を測っていない。
- レビューエージェントは明らかな問題は拾うが、設計能力自体は上げない。
- テストを通すことに最適化される（StrongDM の `return true` の例）→ Holdout シナリオ等の工夫が必須。

## 5. コスト
- 並列実行とリトライはすべてトークン課金。「1回の実行コスト」ではなく「完了した1タスクあたりのコスト」で見るべき（Hashnode）。
- StrongDM の「1人1日1,000ドル」基準は、Simon Willison も驚きをもって取り上げた。チーム規模で掛け算すると年額は大きい。
- Xebia も「ファクトリーが1四半期でAI予算を使い切らないように」と警告。

## 6. セキュリティとガバナンス
- 無人のエージェントがリポジトリにアクセスすれば漏えいリスクがある。資格情報をサンドボックスの外に置くのが緩和策の一つ（Hashnode）。
- StrongDM がアクセス管理・セキュリティ製品の会社であることを、Stanford CodeX の論考は「立ち止まって考えるべき点」として指摘し、「エージェントが作り、エージェントがテストしたものを、誰が信頼するのか」と問うている。
- Wharton の研究（Shaw & Nave, 2026）では、AIの助言が正しいときは93%、間違っているときも80%の割合で人がそれに従った。人間のゲートも形骸化しうる（Sonar 経由）。

## 7. ボトルネックはさらに移動する
- ファクトリーが動くと、ボトルネックは上流（仕様づくり）と下流（流通・普及）へ移る。「アイデアファクトリー」が必要になる（Bob / TimeToBuildBob）。
- 「誰が何をなぜ作るか」というプロダクト判断は自動化されていない。

## 8. 職能と組織
- エンジニアは「プロセスエンジニア」になる（The New Stack）。だが全員がそうなれるわけではない。
- Gas Town 作者自身が、Stage 6〜7未満の人には向かないと警告している。
- Shapiro もレベル5を見たのは5人未満の小さなチームだけだと書いている。大企業でのDark Factoryはまだ実証されていない。

## まとめ：現実的なスタンス

| 主張 | 現実的な解釈 |
|---|---|
| 「人間はもうコードを読まなくていい」 | 一部の領域・小さなチームでは成立しつつある。高リスク領域ではまだ非推奨 |
| 「10〜100倍速くなる」 | 独立検証なし。品質を保つなら2〜3倍が現実的、という当事者の声もある（HumanLayer、利害関係あり） |
| 「生成は解決済み」 | おおむね同意が多い。ただし「検証が仕事の本体」になった |
| 「3〜5年でほとんどの企業がファクトリーを持つ」 | Qodo の Itamar Friedman の見解であり予測モデルではない |

## 参考

- PostHog, "Can software factories actually work?" — https://posthog.com/newsletter/software-factories
- Dev Interrupted, "Everyone building a software factory wants the same proof" — https://devinterrupted.substack.com/p/everyone-building-a-software-factory
- Hashnode, "Suddenly everyone is building an AI software factory" — https://hashnode.com/blog/ai-software-factory
- Stanford CodeX, "Built by Agents, Tested by Agents, Trusted by Whom?" — https://law.stanford.edu/?p=557739
- "A Software Factory Is Not Enough" — https://timetobuildbob.github.io/blog/a-software-factory-is-not-enough/
- ITNEXT, "The unsolvable problem agentic software factories face" — https://itnext.io/the-unsolvable-problem-agentic-software-factories-face-61d1271f5fbb
- Xebia, "Shining Some Light in Dark Agentic Software Factories" — https://xebia.com/articles/shining-some-light-in-dark-agentic-software-factories/
- Maggie Appleton, "Gas Town's Agent Patterns, Design Bottlenecks, and Vibecoding at Scale" — https://maggieappleton.com/gastown
