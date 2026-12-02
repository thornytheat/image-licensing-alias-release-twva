> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 影像授权续期规程问答

文化档案授权专员维护影像续期合同与条款修订，生成附有效合同引文的续期答复。根据签署合同和用途范围回答续期。章节范围与作品标识匹配后，再核验容许使用、地区和有效期。

## 快速运行

在工程根目录执行以下命令。Python 使用 3.11，运行只需要标准库。

```sh
PYTHONPATH=src python3 -m image_licensing demo
PYTHONPATH=src python3 -m image_licensing seed
PYTHONPATH=src python3 -m image_licensing request sample_data/request.json
PYTHONPATH=src python3 -m unittest
```

`demo` 单次输出正常请求、增量变更、异常结果和回滚结果，使用临时目录。演示查询为 `archive reproduction`。缩小合同方权限后，已保存会话和旧发布版本无法再次引用原文。

容器启动后可查看服务状态及当前发布版。

```sh
docker compose up -d --build
curl -sf http://127.0.0.1:18213/healthz
curl -sf http://127.0.0.1:18213/routes
curl -sf http://127.0.0.1:18213/api/rights/answer \
  -H 'Content-Type: application/json' --data-binary @sample_data/request.json
```

`seed`、`request`、`publish`、`rollback`、`health`、`routes`、`serve` 可通过 `python3 -m image_licensing --help` 查看。`--db` 指定持久化位置，默认 `var/catalog.json`。Compose 数据存放在命名卷中，重建服务容器后仍有效。支持具备 pytest 的环境直接执行 `pytest -q`。

## 使用说明

- [接口、数据和发布约定](docs/SPEC.md)
- [业务模块与边界操作](docs/DEPTH.md)
- [实际演练步骤](docs/OPERATIONS.md)
- [维护时的隐私与权限约定](docs/ACCESS.md)
