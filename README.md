# claude-routine-scripts

Claudeのスケジュールタスク（クラウド実行）が毎回curlで取得して使う固定スクリプト置き場。

| フォルダ | スクリプト | 使うタスク |
|---|---|---|
| digest/ | fetch_digest.py（取得・抽出）、build_digest.py（HTML生成） | インプレスWatch昼休みダイジェスト（月〜土 11:45） |
| commute/ | fetch_tenki.py（tenki.jp取得）、judge.py（自転車／バス判定） | 通勤判定 前夜（17:52）・朝の再判定（6:19） |

- タスクはコミットハッシュ固定のURL（raw.githubusercontent.com/…/<コミット>/…）で取得するため、ここを更新しても自動では反映されない。更新したらタスク側のハッシュも書き換える。
- 秘密情報（パスワード・APIキー等）は置かないこと（公開リポジトリ）。
