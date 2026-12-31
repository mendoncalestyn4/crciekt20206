// (as jsx-runtime.ts, for `npm run dev`)
import { jsx, jsxs } from "./jsx-runtime";
import type { ElementType, Key } from "react";
export { Fragment } from "./jsx-runtime";
export type { JSX } from "./jsx-runtime";
export const jsxDEV = (type: ElementType, props: Record<string, unknown>, key?: Key) => (Array.isArray(props.children) ? jsxs : jsx)(type, props, key);
