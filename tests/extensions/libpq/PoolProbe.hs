{-# LANGUAGE OverloadedStrings #-}

import Control.Exception (bracket)
import Control.Monad (when)
import qualified Data.ByteString.Char8 as B
import Data.Pool
import Database.PostgreSQL.Simple
import System.Environment (getArgs, getEnv)
import System.IO (hFlush, hIsEOF, stdin, stdout)

quote :: String -> String
quote value = "'" ++ concatMap escape value ++ "'"
  where
    escape c | c == '\\' || c == '\'' = ['\\', c]
    escape c = [c]

openConnection :: String -> IO Connection
openConnection method = do
  port <- getEnv "PORT"
  login <- if method == "cert"
    then do
      [stage] <- lines <$> readFile "stage"
      pure $ "user=reader sslcert=" ++ quote (stage ++ ".crt")
          ++ " sslkey=" ++ quote (stage ++ ".key")
    else do
      [user, password] <- lines <$> readFile "login"
      pure $ "user=" ++ quote user ++ " password=" ++ quote password
  connectPostgreSQL . B.pack $
    "host=127.0.0.1 dbname=postgres sslmode=verify-full sslrootcert=root.crt port="
      ++ quote port ++ " " ++ login

report :: Connection -> IO Bool
report connection = do
  [Only pid] <- query_ connection "SELECT pg_backend_pid()" :: IO [Only Int]
  print pid
  hFlush stdout
  eof <- hIsEOF stdin
  if eof then pure False else getLine >> pure True

main :: IO ()
main = do
  [method] <- getArgs
  let config = defaultPoolConfig (openConnection method) close 60 2
  bracket (newPool config) destroyAllResources $ \pool ->
    withResource pool $ \first -> do
      next <- report first
      when next $ withResource pool $ \second -> do
        _ <- report second
        pure ()
