# コードグラフ: 解析方式の検討

コードの依存関係をグラフにし、Agentが変更の影響範囲を調べられるようにするための検討資料です。2026-12-26時点の内容で、ADRは「提案中」です。

| 資料 | 内容 |
|---|---|
| [adr-code-graph-analyzer.md](adr-code-graph-analyzer.md) | 解析をどこまで既製品に任せるかのADR |
| [accuracy-testing.md](accuracy-testing.md) | グラフの漏れと誤りを測る方法と、測定結果 |
| [pipeline-map.html](pipeline-map.html) | 処理の流れと選択肢の図解(ダウンロードしてブラウザで開く) |
| [scripts/](scripts/) | 測定と検証に使ったPythonスクリプト |

## スクリプト

| ファイル | 役割 |
|---|---|
| `score_scip.py` | SCIPの結果と比べ、漏れと誤りを数える |
| `trace_plugin.py` | pytestの実行中に起きた呼び出しを記録する |
| `score_runtime.py` | 記録と比べ、漏れを種類別に数える |
| `scip_only.py` | SCIPだけから依存グラフを作る |
| `link_tables.py` | CodeGraphの結果に、SQLAlchemyのモデルとテーブルをつなぐ |

## ADRと図解に未反映のこと

ADRを書いた後の検証でわかったことです。ADRと図解の結論は、まだ更新していません。

- 図解の推奨経路はspannercg、ADRの結論はCodeGraphで、食い違っている。
- PythonのSCIPは、依存ライブラリなしでも精度がほぼ同じだった(Flask 59.7%、httpx 78.3%)。ADRの「SCIPには全repoのビルド環境が要る」は、Pythonには当てはまらない。
- SCIPだけから作った依存グラフも、SCIPを取り込んだspannercgとほぼ同じ数の呼び出しを見つけた(Flask 392組中231と239、httpx 666組中512と516)。
- そのため、CodeGraphにSCIPを重ねる案が有力だが、まだ試していない。
