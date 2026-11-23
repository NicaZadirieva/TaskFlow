import { defineConfig, globalIgnores } from 'eslint/config';
import nextVitals from 'eslint-config-next/core-web-vitals';
import nextTs from 'eslint-config-next/typescript';
import stylistic from '@stylistic/eslint-plugin';
import componentLayerImports from './eslint-rules/component-layer-imports.mjs';

const eslintConfig = defineConfig([
	// 1. Конфиги Next.js — идут первыми, чтобы их можно было переопределить
	...nextVitals,
	...nextTs,

	// 2. Отключаем устаревшие core-правила, если они случайно включены в Next.js
	stylistic.configs['disable-legacy'],

	{
		plugins: {
			'@stylistic': stylistic
		},
		rules: {
			curly: ['error', 'all'],
			'no-nested-ternary': 'error',
			'@stylistic/semi': ['error', 'always', { omitLastInOneLineBlock: true }],
			'@stylistic/comma-dangle': ['error', 'never'],
			'@stylistic/quotes': ['error', 'single'],
			'@stylistic/indent': ['error', 'tab'],

			// Не-стилистические правила остаются без префикса
			'prefer-template': ['error'],
			'prefer-arrow-callback': ['error'],
			'consistent-return': 'error'
		}
	},
	{
		files: ['components/ui/**/*.{ts,tsx}'],
		plugins: {
			architecture: {
				rules: { 'component-layer-imports': componentLayerImports }
			}
		},
		rules: {
			'architecture/component-layer-imports': 'error'
		}
	},

	globalIgnores(['.next/**', 'out/**', 'build/**', 'next-env.d.ts'])
]);

export default eslintConfig;
