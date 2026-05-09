package logger

import (
	"os"
	"time"

	"github.com/rs/zerolog"
	"github.com/rs/zerolog/pkgerrors"
)

var Log zerolog.Logger

func Init(level string, jsonFormat bool) {
	zerolog.ErrorStackMarshaler = pkgerrors.MarshalStack
	zerolog.TimeFieldFormat = time.RFC3339Nano

	if jsonFormat {
		Log = zerolog.New(os.Stdout).With().Timestamp().Caller().Logger()
	} else {
		Log = zerolog.New(zerolog.ConsoleWriter{Out: os.Stderr, TimeFormat: "15:04:05.000"}).With().Timestamp().Caller().Logger()
	}

	lvl, err := zerolog.ParseLevel(level)
	if err != nil {
		lvl = zerolog.InfoLevel
	}
	Log = Log.Level(lvl)
}

func Info() *zerolog.Event   { return Log.Info() }
func Warn() *zerolog.Event   { return Log.Warn() }
func Error() *zerolog.Event  { return Log.Error() }
func Debug() *zerolog.Event  { return Log.Debug() }
func Fatal() *zerolog.Event  { return Log.Fatal() }
func Panic() *zerolog.Event  { return Log.Panic() }