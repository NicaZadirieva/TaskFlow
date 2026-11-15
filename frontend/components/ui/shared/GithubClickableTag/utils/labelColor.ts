export interface LabelColors {
	bg: string;
	text: string;
	border: string;
}

function hexToRgb(hex: string) {
	const digits = hex.replace('#', '');
	const expandedDigits =
		digits.length === 3
			? digits
					.split('')
					.map((digit) => digit + digit)
					.join('')
			: digits;
	const packedColor = parseInt(expandedDigits, 16);
	return {
		red: (packedColor >> 16) & 255,
		green: (packedColor >> 8) & 255,
		blue: packedColor & 255
	};
}

function channelToHex(channel: number): string {
	return Math.max(0, Math.min(255, Math.round(channel)))
		.toString(16)
		.padStart(2, '0');
}

function rgbToHex(red: number, green: number, blue: number): string {
	return `${channelToHex(red)}${channelToHex(green)}${channelToHex(blue)}`;
}

function linearChannel(channel: number): number {
	const normalizedChannel = channel / 255;
	return normalizedChannel <= 0.03928
		? normalizedChannel / 12.92
		: Math.pow((normalizedChannel + 0.055) / 1.055, 2.4);
}

function luminance(hex: string): number {
	const { red, green, blue } = hexToRgb(hex);
	// Linearize sRGB channels before weighting their perceived brightness.
	return (
		0.2126 * linearChannel(red) +
		0.7152 * linearChannel(green) +
		0.0722 * linearChannel(blue)
	);
}

function shade(hex: string, amount: number): string {
	const { red, green, blue } = hexToRgb(hex);
	const shiftChannel = (channel: number) =>
		amount < 0 ? channel * (1 + amount) : channel + (255 - channel) * amount;
	return rgbToHex(shiftChannel(red), shiftChannel(green), shiftChannel(blue));
}

function getLabelTextColor(hex: string, brightness: number): string {
	if (brightness > 0.6) {
		return shade(hex, -0.35);
	}
	if (brightness < 0.15) {
		return shade(hex, 0.25);
	}
	return hex;
}

/** Returns readable text, background and border colors for a hexadecimal label color. */
export function labelColors(rawHex: string): LabelColors {
	const hex = rawHex.replace('#', '').toLowerCase();
	const brightness = luminance(hex);
	const text = getLabelTextColor(hex, brightness);
	const backgroundAlpha = brightness < 0.25 ? '33' : '1F';
	const borderAlpha = brightness < 0.25 ? '88' : '66';
	return {
		bg: `#${hex}${backgroundAlpha}`,
		border: `#${hex}${borderAlpha}`,
		text: `#${text}`
	};
}
