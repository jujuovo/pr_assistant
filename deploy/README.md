# 阿里云 Ubuntu 测试环境

目标：4 vCPU、8GB RAM、40GB 系统盘、5Mbps 公网。使用 Docker Compose 隔离应用依赖；
Web 两进程，OCR 单独一个 worker，共享数据库与材料持久卷。数据库不暴露公网端口。
OCR镜像和模型较大，首次安装前确认磁盘余量。

1. 在服务器安装 Docker Engine 与 Compose 插件，将仓库放入服务器工作目录。
2. 将 deploy/.env.example 复制为 deploy/.env，填写不同的随机数据库密码与 SECRET_KEY。
   DATABASE_URL里的密码必须和POSTGRES_PASSWORD一致；URL特殊字符需要编码。
3. 把已验收的两个OCR模型放入 deploy/models/PP-OCRv5_mobile_det 和
   deploy/models/PP-OCRv5_mobile_rec（包含 inference.yml）。
4. 在 deploy/.env 设置 `PUBLIC_HOST` 为浏览器访问的公网 IPv4 或小写域名，不含协议、路径或端口。
   建议由宿主机 Nginx 负责 HTTPS 和 HTTP 跳转，设置 `SESSION_COOKIE_SECURE=true`。
   旧站仅使用 HTTP 时显式设置 `SESSION_COOKIE_SECURE=false`。此时登录凭证和学生数据会明文传输。
5. 前端容器只绑定 `127.0.0.1:8080`，无需挂载证书。宿主机 Nginx 将页面、API 和附件
   转发至 `http://127.0.0.1:8080`，设置 `proxy_set_header Host $host;`、
   `proxy_set_header X-Forwarded-Proto $scheme;` 和 `proxy_set_header X-Forwarded-For $remote_addr;`。
   后端及数据库不要单独开放公网端口。
   在仓库根目录执行下面的命令。升级前备份，确认迁移容器成功完成，包含 `20261215_password_reset`。

   ```sh
   docker compose --env-file deploy/.env -f deploy/compose.yaml config --quiet
   docker compose --env-file deploy/.env -f deploy/compose.yaml up -d --build
   docker compose --env-file deploy/.env -f deploy/compose.yaml exec frontend nginx -t
   ```
6. 空库迁移只负责结构；还需要学院、三角色账号、活动周期和正式规则包。
   不能在生产库运行prepare_local或竞赛reset工具来代替初始化，不能沿用公开演示密码。
7. 查看 `docker compose -f deploy/compose.yaml logs --tail=100 migrate web worker`。
   OCR模型缺失会让worker启动失败，人工材料通道可独立工作。

部署尚待目标服务器实测。不要把本地SQLite或Compose配置校验当作Ubuntu/PostgreSQL运行验收。

## 账号与申请安全

- 配置 `RESET_SMTP_HOST`、`RESET_MAIL_FROM`，以及邮件服务要求的 `RESET_SMTP_USERNAME` 和
  `RESET_SMTP_PASSWORD`。使用隐式 TLS，`RESET_SMTP_PORT` 默认 465。未配置时无法找回密码。
  密钥只保存在部署环境。使用专门的测试账号和邮箱验证投递，勿使用学生账号做测试。
- 核验存量账号的角色、学院与邮箱，重点检查此前自助注册的教师和管理员。升级会使旧登录会话失效。
  自助找回只向账号原有邮箱发码，间隔至少一分钟，十分钟有效，输错五次失效。更改个人邮箱需要当前密码。
  未绑定邮箱的用户须先核验身份再由管理员在用户管理中补录。批量导入仍使用历史初始密码，避免直接对公网开放这类账号。
- 管理员找回需要另一名有效管理员线下核验身份，在用户管理中点击该账号的钥匙按钮批准发码。
  收件人在登录页依次选择“忘记密码”和“已有邮箱验证码”。请预先准备第二名授权管理员。
  不再允许管理员直接指定他人的新密码或批量重置。
- 会话 Cookie 使用 HttpOnly 和 SameSite=Lax。生产默认仅信任 `https://<PUBLIC_HOST>` 并启用 Secure，
  显式关闭 Secure 时仅信任 `http://<PUBLIC_HOST>`。
  页面与接口保持同源。跨域预检仅放行白名单来源的 GET。不要将 Vite 开发服务器暴露到公网。
- 在系统设置中按北京时间设置完整的申请窗口。时间缺失、维护中或不在窗口内时，提交、重新确认和申诉会返回 409。
  旧申请及旧附件入口已经下线，登录后请使用材料详情查看。
- HTTPS 上线后确认 HTTP 跳到正确的 HTTPS 地址，浏览器证书链有效，登录 Cookie 有 Secure 属性。
  如排查期间可能已有数据外泄，保留访问日志，核查异常下载、提权、找回与角色变动，按学校的数据事件流程处置。

## 持久化与恢复

postgres-data保存数据库；app-data保存所有材料、上传文件和会话；模型由宿主只读挂载。
备份必须同时保留数据库pg_dump、app-data卷和当前配置版本。先暂停写入及worker，再在同一窗口备份；
恢复到独立实例核对附件与记录后再切换。不要执行 `docker compose down -v`，它会删除数据卷。
升级前备份；回滚应用镜像不得擅自downgrade有业务数据的数据库。
