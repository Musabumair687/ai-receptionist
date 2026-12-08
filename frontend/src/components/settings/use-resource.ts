"use client";

import { useEffect, useState } from "react";
import { authenticatedApi } from "@/lib/auth";
import { messageFor } from "./styles";

export function useResource<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    authenticatedApi<T>(path, { signal: controller.signal }).then(
      (value) => { if (!controller.signal.aborted) setData(value); },
      (failure) => { if (!controller.signal.aborted) setError(messageFor(failure)); },
    );
    return () => controller.abort();
  }, [path]);

  return { data, error, setData };
}
