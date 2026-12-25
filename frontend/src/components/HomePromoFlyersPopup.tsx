import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useLanguage } from "../i18n";
import type { HomePopupFlyerPublic, SitePublic } from "../types";
import Icon from "./Icon";

type Props = {
  site: SitePublic;
  flyers: HomePopupFlyerPublic[];
  onDismiss: () => void;
};

export default function HomePromoFlyersPopup({ site, flyers, onDismiss }: Props) {
  const { t } = useLanguage();
  const [index, setIndex] = useState(0);
  const slide = flyers[index] ?? flyers[0];

  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prev;
    };
  }, []);

  if (!slide) return null;

  const artwork = (
    <img
      src={slide.image_url}
      alt={slide.label || ""}
      className="w-full h-auto block rounded-sm shadow-2xl ring-1 ring-[#0B241E]/10"
    />
  );

  return (
    <div
      className="fixed inset-0 z-[110] flex items-center justify-center p-3 sm:p-6"
      role="dialog"
      aria-modal="true"
      aria-label={t("home.popup.aria")}
    >
      <button
        type="button"
        className="absolute inset-0 bg-charcoal/80 backdrop-blur-sm"
        onClick={onDismiss}
        aria-hidden
      />
      <div className="relative z-10 w-full max-w-lg sm:max-w-2xl max-h-[min(92vh,900px)] flex flex-col">
        <button
          type="button"
          onClick={onDismiss}
          className="absolute -top-2 -right-2 z-30 flex h-11 w-11 items-center justify-center rounded-full bg-[#F5F3E9] text-[#0B241E] shadow-lg hover:scale-105 transition-transform"
          aria-label={t("home.popup.close")}
        >
          <Icon name="close" className="text-[24px]" />
        </button>

        <div className="text-center mb-3">
          <p className="font-label text-[10px] tracking-[0.35em] uppercase text-[#F5F3E9]/90">
            {t("home.promo.websiteOnly")}
          </p>
          <p className="font-headline text-lg sm:text-2xl uppercase text-[#F5F3E9] mt-1">
            <span className="text-[#F5F3E9]">{t("home.promo.titlePrimary")} </span>
            <span className="text-[#D4FF3B]">{t("home.promo.titleAccent")}</span>
          </p>
        </div>

        <div className="flex-1 overflow-y-auto min-h-0">
          {slide.link?.startsWith("/") ? (
            <Link to={slide.link} onClick={onDismiss} className="block">
              {artwork}
            </Link>
          ) : slide.link ? (
            <a href={slide.link} className="block" onClick={onDismiss}>
              {artwork}
            </a>
          ) : (
            artwork
          )}
        </div>

        {flyers.length > 1 ? (
          <div className="mt-4 flex items-center justify-center gap-3">
            <button
              type="button"
              className="h-10 w-10 rounded-full bg-[#F5F3E9]/90 text-[#0B241E] flex items-center justify-center disabled:opacity-40"
              disabled={index === 0}
              onClick={() => setIndex((i) => Math.max(0, i - 1))}
              aria-label={t("home.promo.flyerPrev")}
            >
              <Icon name="chevron_left" className="text-[22px]" />
            </button>
            <span className="font-label text-xs text-[#F5F3E9] tabular-nums">
              {index + 1} / {flyers.length}
              {slide.label ? ` · ${slide.label}` : ""}
            </span>
            <button
              type="button"
              className="h-10 w-10 rounded-full bg-[#F5F3E9]/90 text-[#0B241E] flex items-center justify-center disabled:opacity-40"
              disabled={index >= flyers.length - 1}
              onClick={() => setIndex((i) => Math.min(flyers.length - 1, i + 1))}
              aria-label={t("home.promo.flyerNext")}
            >
              <Icon name="chevron_right" className="text-[22px]" />
            </button>
          </div>
        ) : null}
      </div>
    </div>
  );
}