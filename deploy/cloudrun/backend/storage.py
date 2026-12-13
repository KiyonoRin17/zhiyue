"""对象存储可插拔适配层（作业三：签到照片 / 场地图片）。

三种后端通过 ZHIYUE_STORAGE 切换：
  local  本地文件系统（默认，零依赖，适合本地演示）
  cos    腾讯云 COS（需 pip install cos-python-sdk-v5）
  oss    阿里云 OSS（需 pip install oss2）

设计约束：二进制文件不进数据库，DB 里只存返回的可访问 URL。
云 SDK 缺失或密钥未配置时自动降级到 local，并在返回值里标注 backend，
保证"本地能跑、联调不崩"。
"""
import os
import uuid
from datetime import datetime
from . import config


class StorageResult:
    def __init__(self, url, backend, key):
        self.url = url
        self.backend = backend
        self.key = key

    def as_dict(self):
        return {"url": self.url, "backend": self.backend, "key": self.key}


def _safe_name(filename):
    """保留扩展名，主体用 UUID，避免中文/空格/路径穿越。"""
    ext = os.path.splitext(filename or "")[1].lower()
    if len(ext) > 10 or not ext.startswith("."):
        ext = ".bin"
    return datetime.now().strftime("%Y/%m/%d/") + uuid.uuid4().hex + ext


def _save_local(data, filename):
    key = _safe_name(filename)
    dest = os.path.join(config.STORAGE_LOCAL_DIR, key.replace("/", os.sep))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as f:
        f.write(data)
    if config.STORAGE_BASE_URL:
        url = config.STORAGE_BASE_URL.rstrip("/") + "/" + key.replace(os.sep, "/")
    else:
        url = "/static/uploads/" + key.replace(os.sep, "/")
    return StorageResult(url, "local", key)


def _save_cos(data, filename):
    try:
        from qcloud_cos import CosConfig, CosS3Client
    except ImportError:
        return _save_local(data, filename)
    if not (config.COS_SECRET_ID and config.COS_SECRET_KEY and config.COS_BUCKET):
        return _save_local(data, filename)
    client = CosS3Client(CosConfig(
        Region=config.COS_REGION,
        SecretId=config.COS_SECRET_ID,
        SecretKey=config.COS_SECRET_KEY,
        Scheme="https",
    ))
    key = _safe_name(filename)
    client.put_object(Bucket=config.COS_BUCKET, Body=data, Key=key)
    url = f"https://{config.COS_BUCKET}.cos.{config.COS_REGION}.myqcloud.com/{key}"
    return StorageResult(url, "cos", key)


def _save_oss(data, filename):
    try:
        import oss2
    except ImportError:
        return _save_local(data, filename)
    if not (config.OSS_ACCESS_KEY_ID and config.OSS_ACCESS_KEY_SECRET and config.OSS_BUCKET):
        return _save_local(data, filename)
    endpoint = f"https://{config.OSS_REGION}.aliyuncs.com"
    auth = oss2.Auth(config.OSS_ACCESS_KEY_ID, config.OSS_ACCESS_KEY_SECRET)
    bucket = oss2.Bucket(auth, endpoint, config.OSS_BUCKET)
    key = _safe_name(filename)
    bucket.put_object(key, data)
    # OSS 新建桶默认私有读，直接拼 URL 会 403；用签名 URL 保证"返回可访问 URL"。
    try:
        url = bucket.sign_url("GET", key, config.OSS_URL_EXPIRE)
        backend = "oss"
    except Exception:
        # 兜底：桶若设为公共读，可直接拼 URL
        url = f"https://{config.OSS_BUCKET}.{config.OSS_REGION}.aliyuncs.com/{key}"
        backend = "oss-public"
    return StorageResult(url, backend, key)


def save(data, filename):
    """上传字节数据，返回 StorageResult（含可访问 URL）。"""
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError("上传内容必须是 bytes")
    backend = config.STORAGE_TYPE
    if backend == "cos":
        return _save_cos(data, filename)
    if backend == "oss":
        return _save_oss(data, filename)
    return _save_local(data, filename)


def active_backend():
    """返回当前实际生效的后端（云 SDK/密钥缺失时会降级为 local）。"""
    backend = config.STORAGE_TYPE
    if backend == "cos":
        try:
            import qcloud_cos  # noqa: F401
            if config.COS_SECRET_ID and config.COS_SECRET_KEY and config.COS_BUCKET:
                return "cos"
        except ImportError:
            pass
        return "local"
    if backend == "oss":
        try:
            import oss2  # noqa: F401
            if config.OSS_ACCESS_KEY_ID and config.OSS_ACCESS_KEY_SECRET and config.OSS_BUCKET:
                return "oss"
        except ImportError:
            pass
        return "local"
    return "local"
