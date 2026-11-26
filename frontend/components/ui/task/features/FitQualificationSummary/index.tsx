import { Tag, Typography } from 'antd';
import type { FitEstimateResponse } from '@/api/requests/task/fit_estimate/types';

const risks = {
	low: { color: 'green', label: 'Низкий риск' },
	high: { color: 'orange', label: 'Высокий риск' },
	unknown: { color: 'default', label: 'Риск неизвестен' }
};

/** Explain qualification separately from the financial match reported by exact. */
export default function FitQualificationSummary({ value }: {
	value: NonNullable<FitEstimateResponse['additions'][number]['qualification']>;
}) {
	const risk = risks[value.risk];
	return (
		<Typography.Text>
			{' · '}Квалификация: {value.level ?? 'не указана'}; оценка соответствия:{' '}
			{Math.round(Number(value.score) * 100)}% <Tag color={risk.color}>{risk.label}</Tag>
		</Typography.Text>
	);
}
