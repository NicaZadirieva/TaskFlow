import path from 'node:path';
import { fileURLToPath } from 'node:url';

const frontendDirectory = fileURLToPath(new URL('../', import.meta.url));
const uiDirectory = path.join(frontendDirectory, 'components/ui');
const layers = new Set(['widgets', 'entities', 'features']);
const allowedLayers = {
	widgets: new Set(['entities']),
	entities: new Set(['features']),
	features: new Set(['features'])
};

function getUiLocation(filename) {
	const relative = path.relative(uiDirectory, filename);
	if (relative.startsWith('..') || path.isAbsolute(relative)) {
		return null;
	}
	const [domain, layer, component] = relative.split(path.sep);
	return { domain, layer: layers.has(layer) ? layer : null, component };
}

function resolveImport(filename, specifier) {
	if (specifier.startsWith('@/')) {
		return path.resolve(frontendDirectory, specifier.slice(2));
	}
	if (specifier.startsWith('.')) {
		return path.resolve(path.dirname(filename), specifier);
	}
	return null;
}

function isDomainBarrel(filename, location) {
	if (location.domain === 'shared' || location.layer) {
		return false;
	}
	const parts = path.relative(uiDirectory, filename).split(path.sep);
	return (
		parts.length === 1 ||
		(parts.length === 2 &&
			['index', 'index.ts', 'index.tsx'].includes(parts[1]))
	);
}

const componentLayerImports = {
	meta: {
		type: 'problem',
		docs: {
			description:
				'Enforce widgets → entities → features component dependencies.'
		},
		schema: [],
		messages: {
			forbiddenLayer:
				'{{source}} components cannot import {{target}} components.',
			domainBarrel:
				'Import a component directly so its layer can be checked; domain barrels can hide forbidden dependencies.'
		}
	},
	create(context) {
		const filename = context.filename;
		const source = getUiLocation(filename);
		if (!source?.layer) {
			return {};
		}
		function checkImport(node) {
			if (typeof node?.value !== 'string') {
				return;
			}
			const resolved = resolveImport(filename, node.value);
			const target = resolved && getUiLocation(resolved);
			if (!target) {
				return;
			}
			if (isDomainBarrel(resolved, target)) {
				context.report({ node, messageId: 'domainBarrel' });
				return;
			}
			if (!target.layer) {
				return;
			}
			if (
				source.domain === target.domain &&
				source.layer === target.layer &&
				source.component === target.component
			) {
				return;
			}
			if (!allowedLayers[source.layer].has(target.layer)) {
				context.report({
					node,
					messageId: 'forbiddenLayer',
					data: { source: source.layer, target: target.layer }
				});
			}
		}
		return {
			ImportDeclaration(node) {
				checkImport(node.source);
			},
			ExportNamedDeclaration(node) {
				checkImport(node.source);
			},
			ExportAllDeclaration(node) {
				checkImport(node.source);
			},
			ImportExpression(node) {
				checkImport(node.source);
			},
			CallExpression(node) {
				if (
					node.callee.type === 'Identifier' &&
					node.callee.name === 'require'
				) {
					checkImport(node.arguments[0]);
				}
			}
		};
	}
};

export default componentLayerImports;
