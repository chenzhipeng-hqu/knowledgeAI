# KnowledgeAI 浏览器插件

将当前网页保存到本地 KnowledgeAI 知识库。

## 安装

1. 确保 KnowledgeAI 后端已启动（`python -m backend.main`，运行在 `http://localhost:8000`）
2. 打开 Chrome 或 Edge，访问 `chrome://extensions/`
3. 开启右上角「开发者模式」
4. 点击「加载已解压的扩展程序」，选择本目录（`browser_extension/`）
5. 插件图标出现在工具栏后即可使用

## 使用

1. 访问任意网页
2. 点击工具栏中的 🧠 图标
3. 确认标题，选择分类（可选），点击「保存到知识库」
4. 显示 ✅ 后自动关闭
