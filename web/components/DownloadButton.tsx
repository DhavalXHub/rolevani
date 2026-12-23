import { Button } from "@astryxdesign/core/Button";
import type { ComponentProps } from "react";

// A plain link. The router's own link would load the file in the background before anyone asks for it.
const PlainLink = (props: ComponentProps<"a">) => <a {...props}>{props.children}</a>;

export function DownloadButton({ label, href }: { label: string; href: string }) {
  return <Button label={label} href={href} as={PlainLink} size="lg" />;
}
