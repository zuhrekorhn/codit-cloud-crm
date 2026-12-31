import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";

import { ApiError, SignedOutError } from "./api";

export function createQueryClient(): QueryClient {
  const onError = (error: Error) => {
    if (error instanceof SignedOutError) void client.invalidateQueries({ queryKey: ["session"] });
  };
  const client = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: {
      queries: {
        // Yetki ya da kayıt yoksa yeniden denemek sonucu değiştirmez, yalnızca bekletir.
        retry: (count, error) =>
          count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
      },
    },
  });
  return client;
}
