import js from '@eslint/js'
import globals from 'globals'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import tseslint from 'typescript-eslint'
import { defineConfig, globalIgnores } from 'eslint/config'

/**
 * Flat config for ESLint 9 + eslint-plugin-react-hooks 5.x + eslint-plugin-react-refresh 0.4.x
 *
 * Note: eslint-plugin-react-hooks v5 exports flat configs directly under `configs`:
 *   - `recommended-latest`：最新推荐规则（优先使用）
 *   - `recommended`：同 recommended-latest
 *   - `recommended-legacy`：兼容旧式 ESLint config
 * 旧版 `configs.flat.recommended` 已在 v5 中移除。
 */
export default defineConfig([
  globalIgnores(['dist']),
  {
    files: ['**/*.{ts,tsx}'],
    extends: [
      js.configs.recommended,
      tseslint.configs.recommended,
      reactHooks.configs['recommended-latest'],
      reactRefresh.configs.vite,
    ],
    languageOptions: {
      ecmaVersion: 2020,
      globals: globals.browser,
    },
  },
  {
    // 允许同文件中混合导出组件与工具函数 / 常量 / 模块级 API
    // - ui/** 与 theme/llm 组件库：shadcn 生态惯例
    // - project/utils.tsx：项目详情页内共用的组件 + 纯函数（formatEdgeDisplay 等）
    // - lib/confirm.tsx：导出 ConfirmHost 组件 + confirm() 全局 API，是一个自洽模块
    files: [
      'src/components/ui/**/*.{ts,tsx}',
      'src/components/theme/ThemeProvider.tsx',
      'src/components/llm/ProviderBrand.tsx',
      'src/components/project/utils.tsx',
      'src/lib/confirm.tsx',
    ],
    rules: {
      'react-refresh/only-export-components': 'off',
    },
  },
])
