{-# LANGUAGE OverloadedStrings #-}
import Control.Exception (bracket)
import Data.Pool
import Database.PostgreSQL.Simple
import qualified Data.ByteString.Char8 as B
import System.Environment
import System.IO

report :: Connection -> IO ()
report c = do
  [Only pid] <- query_ c "select pg_backend_pid()" :: IO [Only Int]
  print pid
  hFlush stdout
  _ <- getLine
  pure ()

main :: IO ()
main = do
  dsn <- getEnv "DATABASE_URL_FILE" >>= B.readFile
  let config = defaultPoolConfig (connectPostgreSQL dsn) close 60 2
  direct <- getEnv "DIRECT"
  let single = bracket (connectPostgreSQL dsn) close
  if direct == "yes"
    then single $ \first -> report first >> single report
    else bracket (newPool config) destroyAllResources $ \pool ->
      withResource pool $ \first -> do
        report first
        withResource pool report
