import assert from 'node:assert/strict';
import { describe, it, test } from 'node:test';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { ESLint, RuleTester } from 'eslint';
import typescriptParser from '@typescript-eslint/parser';
import componentLayerImports from '../eslint-rules/component-layer-imports.mjs';

const frontendDirectory = fileURLToPath(new URL('../', import.meta.url));
const componentFile = (layer, name = 'Source') =>
	path.join(frontendDirectory, `components/ui/task/${layer}/${name}/index.tsx`);

RuleTester.describe = describe;
RuleTester.it = it;
const tester = new RuleTester();
tester.run('component-layer-imports', componentLayerImports, {
	valid: [
		{
			filename: componentFile('widgets'),
			code: 'import Component from \'../../entities/Target\';'
		},
		{
			filename: componentFile('entities'),
			code: 'import Component from \'../../features/Target\';'
		},
		{
			filename: componentFile('features'),
			code: 'import Component from \'../Target\';'
		},
		{
			filename: componentFile('widgets'),
			code: 'import styles from \'./index.module.css\';'
		},
		{
			filename: componentFile('entities'),
			code: 'import typeValue from \'./types\';'
		},
		{
			filename: componentFile('features'),
			code: 'import { User } from \'@/entities/user.interface\';'
		},
		{
			filename: componentFile('widgets'),
			code: 'import { TaskNote } from \'@/components/ui/shared\';'
		},
		{
			filename: componentFile('entities'),
			code: 'import Component from \'@/components/ui/assignees/features/Target\';'
		},
		{
			filename: path.join(frontendDirectory, 'app/page.tsx'),
			code: 'import Component from \'@/components/ui/task/widgets/Target\';'
		}
	],
	invalid: [
		{
			filename: componentFile('widgets'),
			code: 'import Component from \'../../features/Target\';',
			errors: [{ messageId: 'forbiddenLayer' }]
		},
		{
			filename: componentFile('widgets'),
			code: 'import Component from \'../Target\';',
			errors: [{ messageId: 'forbiddenLayer' }]
		},
		{
			filename: componentFile('entities'),
			code: 'import Component from \'../Target\';',
			errors: [{ messageId: 'forbiddenLayer' }]
		},
		{
			filename: componentFile('entities'),
			code: 'import Component from \'../../widgets/Target\';',
			errors: [{ messageId: 'forbiddenLayer' }]
		},
		{
			filename: componentFile('features'),
			code: 'import Component from \'@/components/ui/task/entities/Target\';',
			errors: [{ messageId: 'forbiddenLayer' }]
		},
		{
			filename: componentFile('features'),
			code: 'import Component from \'@/components/ui/user/widgets/Target\';',
			errors: [{ messageId: 'forbiddenLayer' }]
		},
		{
			filename: componentFile('features'),
			code: 'export { default } from \'../../entities/Target\';',
			errors: [{ messageId: 'forbiddenLayer' }]
		},
		{
			filename: componentFile('features'),
			code: 'export * from \'../../widgets/Target\';',
			errors: [{ messageId: 'forbiddenLayer' }]
		},
		{
			filename: componentFile('features'),
			code: 'const Component = import(\'../../entities/Target\');',
			errors: [{ messageId: 'forbiddenLayer' }]
		},
		{
			filename: componentFile('widgets'),
			code: 'const Component = require(\'../../features/Target\');',
			errors: [{ messageId: 'forbiddenLayer' }]
		},
		{
			filename: componentFile('features'),
			code: 'import { TaskEditor } from \'@/components/ui/task\';',
			errors: [{ messageId: 'domainBarrel' }]
		}
	]
});

test('all UI components follow the component layer boundaries', async () => {
	const eslint = new ESLint({
		cwd: frontendDirectory,
		overrideConfigFile: true,
		overrideConfig: [
			{
				files: ['components/ui/**/*.{ts,tsx}'],
				languageOptions: { parser: typescriptParser },
				plugins: {
					architecture: {
						rules: { 'component-layer-imports': componentLayerImports }
					}
				},
				rules: { 'architecture/component-layer-imports': 'error' }
			}
		]
	});
	const results = await eslint.lintFiles(['components/ui/**/*.{ts,tsx}']);
	const errors = results.flatMap((result) =>
		result.messages.map(
			(message) =>
				`${path.relative(frontendDirectory, result.filePath)}:${message.line} ${message.message}`
		)
	);
	assert.deepEqual(errors, []);
});
