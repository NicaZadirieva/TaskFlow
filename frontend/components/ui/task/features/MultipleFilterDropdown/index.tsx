'use client';

import styles from './index.module.css';
import { Select } from 'antd';
import cn from 'classnames';
import { useState } from 'react';
import ColoredFilterOption from '../../../shared/ColoredFilterOption';
import MultipleFilterDropdownProps from './MultipleFilterDropdownProps.props';
import FilterSelectionLabel from '../FilterSelectionLabel';
import icons from '../../filter-icons.module.css';

export default function MultipleFilterDropdown({
	storage,
	optionsGroupName,
	widthInPx,
	showSearch = false,
	value,
	onChange
}: MultipleFilterDropdownProps) {
	// fallback для неконтролируемого использования
	const [local, setLocal] = useState<string[]>([]);
	const isControlled = value !== undefined && onChange !== undefined;
	const selected = isControlled ? value! : local;

	const handleChange = (next: string[]) => {
		if (isControlled) {
			onChange!(next);
		} else {
			setLocal(next);
		}
	};

	return (
		<Select
			suffixIcon={<span className={icons.arrow} aria-hidden="true" />}
			className={cn({ [styles.active]: selected.length > 0 })}
			style={{ width: widthInPx }}
			mode="multiple"
			value={selected}
			onChange={(v) => handleChange((v ?? []) as string[])}
			showSearch={showSearch ? { optionFilterProp: 'label' } : false}
			maxTagCount={0}
			maxTagPlaceholder={(omittedValues) => (
				<FilterSelectionLabel
					count={omittedValues.length}
					filterName={optionsGroupName}
				/>
			)}
			placeholder={
				<FilterSelectionLabel count={0} filterName={optionsGroupName} />
			}
			options={storage}
			optionRender={(option) => {
				const v = String(option.value ?? '');
				const l = String(option.label ?? '');
				const dot = option.data?.dotHexColor;
				return (
					<ColoredFilterOption
						key={v}
						data={{ label: l, value: v, dotHexColor: dot }}
						isActive={selected.includes(v)}
						dotHexColor={dot}
					/>
				);
			}}
		/>
	);
}
