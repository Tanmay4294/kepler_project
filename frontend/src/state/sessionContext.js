import { createContext, useContext } from "react";

export const SessionContext = createContext(null);

export const useSession = () => useContext(SessionContext);

export const allConfirmed = (fields) =>
  fields.length > 0 && fields.every((f) => f.confirmed);
