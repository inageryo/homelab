# homelab

Ubuntu Server 24.04 LTS 上の単一ノード K3s クラスタを管理する。
現在は Ansible で SSH 接続と K3s サービスの稼働を確認できる。
OS と K3s の構築自動化は今後追加する。

## ローカルでの検証

Python 3.14 を使用する。以下はリポジトリのルートで実行する。
構文と対象ホストの確認には自宅 LAN への接続は不要。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
ansible-playbook -i ansible/inventory/home.yml ansible/verify.yml --syntax-check
ansible-playbook -i ansible/inventory/home.yml ansible/verify.yml --list-hosts
```

## 実機の稼働確認

Mac の SSH 設定でホスト名 k8s-01 に接続できることが前提。
必要に応じて ssh-add で鍵を登録する。以下は sudo 不要で、サーバーの設定を変更しない。

```sh
ssh -o BatchMode=yes k8s-01 true
ansible-playbook -i ansible/inventory/home.yml ansible/verify.yml
```

成功時は ok=2、changed=0、unreachable=0、failed=0 になる。
Kubernetes Node の Ready 状態は別途 kubectl で確認する。

## CI/CD の設計案

1. PR では GitHub ホストランナーで lint と構文チェックを実行する。自宅 LAN への経路や秘密情報は渡さない。
2. main の承認済みコミットを対象に手動でデプロイを開始する。Tailscale 経由で対象ノードの SSH に接続し、専用の認証情報で Ansible を実行する。
3. 差分確認後に同じコミットを適用し、SSH 再接続、K3s と Node の状態を確認する。

初回構築と VPN 障害時は自宅 LAN から同じ Playbook を利用する。
SSH 秘密鍵、kubeconfig、トークン、平文の Secret、バックアップはコミットしない。
