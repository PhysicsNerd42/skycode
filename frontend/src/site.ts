import { useEffect, useState } from "react";
import { api, type Site } from "./api";

let request: Promise<Site> | undefined;

/** The home station's details, fetched once per page load. */
export function useSite(): Site | null {
  const [site, setSite] = useState<Site | null>(null);
  useEffect(() => {
    request ??= api.site();
    request.then(setSite).catch(() => {
      request = undefined;
    });
  }, []);
  return site;
}
