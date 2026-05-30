"use client";

import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import type { ModelInfo, ModelsResponse } from "@/types/model";

export function useModelCatalog() {
  const token = useAuthStore((s) => s.accessToken);
  const [models, setModels] = useState<ModelInfo[]>([]);

  useEffect(() => {
    if (!token) {
      setModels([]);
      return;
    }
    let alive = true;
    apiFetch<ModelsResponse>("/api/v1/models", {}, token)
      .then((res) => {
        if (alive) setModels(res.models);
      })
      .catch(() => {
        if (alive) setModels([]);
      });
    return () => {
      alive = false;
    };
  }, [token]);

  const getModel = useCallback(
    (modelId: string) => models.find((m) => m.id === modelId),
    [models],
  );

  return { models, getModel };
}
