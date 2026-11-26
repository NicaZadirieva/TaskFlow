'use client';

import { Select, Space, Switch, Typography } from 'antd';
import type { FitEstimateRequest } from '@/api/requests/task/fit_estimate/types';

const levels = [1, 2, 3, 4, 5].map((value) => ({ value, label: `Уровень ${value}` }));

/** Configure admission and preference independently of planned effort and rates. */
export default function FitQualificationControls({ value, onChange, disabled }: {
	value: FitEstimateRequest['qualification'];
	onChange: (value: FitEstimateRequest['qualification']) => void;
	disabled: boolean;
}) {
	return (
		<Space orientation="vertical">
			<Space wrap>
				<Switch
					aria-label="Учитывать квалификацию"
					checked={value != null}
					disabled={disabled}
					onChange={(checked) => onChange(checked ? { preferred_level: 5 } : undefined)}
				/>
				<Typography.Text>Учитывать квалификацию</Typography.Text>
			</Space>
			{value && (
				<>
					<Space wrap>
						<label htmlFor="fit-minimum-level">Минимальный уровень (допуск)</label>
						<Select
							id="fit-minimum-level"
							allowClear
							placeholder="Без ограничения"
							options={levels}
							value={value.minimum_level ?? undefined}
							disabled={disabled}
							onChange={(minimum_level) => onChange({ ...value, minimum_level })}
						/>
					</Space>
					<Space wrap>
						<label htmlFor="fit-preferred-level">Желательный уровень</label>
						<Select
							id="fit-preferred-level"
							options={levels}
							value={value.preferred_level ?? 5}
							disabled={disabled}
							onChange={(preferred_level) => onChange({ ...value, preferred_level })}
						/>
					</Space>
					<Typography.Text type="secondary">
						Минимум исключает исполнителей без уровня и ниже допуска. Желательный
						уровень влияет на оценку и риск. Часы и ставки не умножаются на коэффициент.
					</Typography.Text>
				</>
			)}
		</Space>
	);
}
