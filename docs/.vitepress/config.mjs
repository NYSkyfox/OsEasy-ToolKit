import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { markdown } from "./markdown.mjs";

const docsRoot = fileURLToPath(new URL("..", import.meta.url));
const base = process.env.DOCS_BASE || "/";

function titleOf(rel) {
  const source = fs.readFileSync(path.join(docsRoot, rel), "utf8");
  const heading = source.split(/\r?\n/).slice(0, 120).find((line) => /^#\s+/.test(line));
  return heading ? heading.replace(/^#\s+/, "").replace(/[*`]/g, "").trim() : path.basename(rel, ".md");
}

function markdownFiles(relDir) {
  const dir = path.join(docsRoot, relDir);
  return fs.readdirSync(dir, { withFileTypes: true })
    .filter((entry) => entry.isFile() && entry.name.endsWith(".md") && entry.name !== "index.md")
    .map((entry) => entry.name)
    .sort((a, b) => a.localeCompare(b, "en"));
}

function item(rel, link) {
  return { text: titleOf(rel), link };
}

const reportGroups = [
  ["behaviorcontrol", "行为管控"],
  ["channelscan", "频道扫描"],
  ["chat", "师生消息"],
  ["devicecontrol", "设备控制"],
  ["drivers", "驱动与安装器"],
  ["impersonation", "协议分析"],
  ["mmpc", "MMPC"],
  ["multiclient", "MultiClient"],
  ["others", "其他组件"],
  ["pcap", "现场抓包"],
  ["remotecommand", "远程命令"],
  ["screenbroadcast", "屏幕广播"],
  ["student", "学生端"],
  ["teacher", "教师端"],
];

const reportSidebar = [
  {
    text: "总览",
    items: [
      item("oseasy/reports/README.md", "/oseasy/reports/"),
      item("oseasy/reports/00_SYSTEM_ARCHITECTURE.md", "/oseasy/reports/00_SYSTEM_ARCHITECTURE"),
      item("oseasy/reports/99_CONCLUSION.md", "/oseasy/reports/99_CONCLUSION"),
    ],
  },
  ...reportGroups.map(([dir, text]) => ({
    text,
    collapsed: true,
    items: markdownFiles(`oseasy/reports/${dir}`).map((name) => {
      const rel = `oseasy/reports/${dir}/${name}`;
      return item(rel, `/${rel.replace(/\.md$/, "")}`);
    }),
  })),
];

const analysisSidebar = [
  {
    text: "分析记录",
    items: [
      { text: "分析记录索引", link: "/oseasy/analysis/" },
      ...markdownFiles("oseasy/analysis").map((name) => {
        const rel = `oseasy/analysis/${name}`;
        return item(rel, `/${rel.replace(/\.md$/, "")}`);
      }),
    ],
  },
];

const toolSidebar = [{
  text: "工具开发",
  collapsed: false,
  items: [
    { text: "工具开发概览", link: "/development/tools/" },
    { text: "首页状态总览", link: "/development/tools/home" },
    { text: "伪教师端实现", link: "/development/tools/fake-teacher" },
    { text: "伪学生端实现", link: "/development/tools/fake-student" },
    { text: "9030 命令页", link: "/development/tools/mmpc9030" },
    { text: "远程 Agent", link: "/development/tools/remote-agent" },
    { text: "8045 LissHelper", link: "/development/tools/lisshelper8045" },
    { text: "ARP 与局域网扫描", link: "/development/tools/arp-scan" },
    { text: "补丁模块", link: "/development/tools/patch" },
    { text: "OsEasy 配置", link: "/development/tools/oseasy-config" },
    { text: "抓包与高级工具", link: "/development/tools/capture-advanced" },
    { text: "VOI 还原", link: "/development/tools/voi" },
    { text: "解锁动作", link: "/development/tools/unlock" },
    { text: "挂载模块", link: "/development/tools/mount" },
    { text: "其他工具", link: "/development/tools/other" },
    { text: "GUI 与 CLI", link: "/development/tools/gui-cli" },
  ],
}];

const guideSidebar = [{
  text: "使用教程",
  items: [{ text: "使用教程", link: "/guide/" }],
}];

const developmentSidebar = [
  {
    text: "项目开发",
    items: [
      { text: "架构说明", link: "/development/ARCHITECTURE" },
      { text: "开发路线", link: "/development/ROADMAP" },
      { text: "变更日志", link: "/development/CHANGELOG" },
      { text: "文档规范", link: "/development/DOC-STYLE" },
    ],
  },
  ...toolSidebar,
];

export default {
  base,
  title: "OsEasy-ToolKit",
  description: "Os-Easy 教学系统协议分析与本机资产自检工具集文档",
  lang: "zh-CN",
  head: [
    ["meta", { name: "color-scheme", content: "light dark" }],
    ["meta", { name: "supported-color-schemes", content: "light dark" }],
    ["meta", { name: "darkreader-lock" }],
  ],
  cleanUrls: true,
  lastUpdated: true,
  rewrites: {
    "oseasy/reports/README.md": "oseasy/reports/index.md",
  },
  markdown,
  themeConfig: {
    logo: {
      light: "/logo-light.svg",
      dark: "/logo-dark.svg",
      alt: "OsEasy-ToolKit Logo",
    },
    nav: [
      { text: "首页", link: "/" },
      { text: "使用教程", link: "/guide/" },
      { text: "工具开发", link: "/development/tools/" },
      {
        text: "项目开发",
        items: [
          { text: "架构说明", link: "/development/ARCHITECTURE" },
          { text: "开发路线", link: "/development/ROADMAP" },
          { text: "变更日志", link: "/development/CHANGELOG" },
          { text: "文档规范", link: "/development/DOC-STYLE" },
        ],
      },
      {
        text: "OsEasy 分析",
        items: [
          { text: "分析总览", link: "/oseasy/" },
          { text: "分析记录", link: "/oseasy/analysis/" },
          { text: "分析报告", link: "/oseasy/reports/" },
        ],
      },
    ],
    sidebar: {
      "/guide/": guideSidebar,
      "/development/": developmentSidebar,
      "/oseasy/reports/": reportSidebar,
      "/oseasy/analysis/": analysisSidebar,
      "/oseasy/": [
        {
          text: "OsEasy 分析",
          items: [
            { text: "分析总览", link: "/oseasy/" },
            { text: "分析记录", link: "/oseasy/analysis/" },
            { text: "分析报告", link: "/oseasy/reports/" },
          ],
        },
      ],
      "/": [
        ...guideSidebar,
        ...developmentSidebar,
        {
          text: "OsEasy 分析文档",
          items: [
            { text: "分析总览", link: "/oseasy/" },
            { text: "分析记录", link: "/oseasy/analysis/" },
            { text: "分析报告", link: "/oseasy/reports/" },
          ],
        },
      ],
    },
    socialLinks: [
      { icon: "github", link: "https://github.com/NYSkyfox/OsEasy-ToolKit" },
    ],
    search: {
      provider: "local",
      options: {
        translations: {
          button: { buttonText: "搜索", buttonAriaLabel: "搜索" },
          modal: {
            noResultsText: "没有找到相关结果",
            resetButtonTitle: "清除",
            backButtonTitle: "返回",
            footer: { selectText: "选择", navigateText: "切换", closeText: "关闭" },
            displayDetails: "共 {0} 条结果",
          },
        },
      },
    },
    outline: { level: "deep", label: "本页目录" },
    docFooter: { prev: "上一页", next: "下一页" },
    lastUpdated: { text: "最后更新" },
    sidebarMenuLabel: "菜单",
    returnToTopLabel: "返回顶部",
    darkModeSwitchLabel: "切换暗色模式",
    lightModeSwitchTitle: "切换到浅色模式",
    darkModeSwitchTitle: "切换到深色模式",
    notFound: {
      title: "页面不存在",
      quote: "你来到了未知的领域……要不返回首页看看？",
      linkLabel: "返回首页",
      linkText: "返回首页",
    },
    footer: {
      message: "OsEasy-ToolKit 文档与研究报告",
      copyright: "文档内容用于自有或已获授权的环境",
    },
  },
};
