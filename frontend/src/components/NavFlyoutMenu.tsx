import { Link } from "react-router-dom";
import { AuctionLiveDot } from "./AuctionLiveBadge";

export interface NavFlyoutLink {
  key: string;
  label: string;
  to: string;
  livePulse?: boolean;
}

/** Single-column hover menu (learning, quizzes, auctions, …). */
export default function NavFlyoutMenu({ links }: { links: NavFlyoutLink[] }) {
  return (
    <ul className="py-2 min-w-[240px]">
      {links.map((item) => (
        <li key={item.key}>
          <Link
            to={item.to}
            className="flex items-center gap-2 px-4 py-2.5 font-label text-label-caps uppercase text-secondary hover:text-forest-green hover:bg-surface-container-low transition-colors whitespace-nowrap"
          >
            {item.livePulse ? <AuctionLiveDot /> : null}
            <span>{item.label}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}