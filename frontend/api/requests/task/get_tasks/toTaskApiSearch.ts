/** Converts page URL filters to backend query names; presentation stays local. */
export function toTaskApiSearch(search?: URLSearchParams): URLSearchParams {
	const params = new URLSearchParams(search);
	for (const [pageKey, apiKey] of [
		['tag', 'tag_ids'],
		['user', 'user_ids'],
		['sortBy', 'sort_by'],
		['sortOrder', 'sort_order']
	]) {
		const values = params.getAll(pageKey);
		if (values.length > 0) {
			params.delete(apiKey);
			for (const value of values) {
				params.append(apiKey, value);
			}
			params.delete(pageKey);
		}
	}
	params.delete('view');
	params.delete('reportProject');
	params.delete('reportType');
	return params;
}
