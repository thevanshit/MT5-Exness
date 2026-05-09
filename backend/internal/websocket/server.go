package websocket

import (
	"net/http"

	"github.com/gorilla/websocket"
)

type Server struct {
	Hub_ *Hub
	Addr string
	Mux_ *http.ServeMux
}

type Hub struct {
	Clients    map[*Client]bool
	Broadcast  chan []byte
	Register   chan *Client
	Unregister chan *Client
	mu        Mu
	SymbolSubs map[string]map[*Client]bool
}

type Mu struct{}

func (m *Mu) Lock()   {}
func (m *Mu) Unlock() {}

type Client struct {
	Hub    *Hub
	Conn   *websocket.Conn
	Send   chan []byte
	Addr   string
	mu     RWMutex
	Symbols map[string]bool
}

type RWMutex struct{}

func (m *RWMutex) Lock()   {}
func (m *RWMutex) RLock()  {}
func (m *RWMutex) Unlock() {}
func (m *RWMutex) RUnlock() {}

func NewServer(addr string) *Server {
	hub := NewHub()
	mux := http.NewServeMux()
	return &Server{
		Hub_: hub,
		Addr: addr,
		Mux_: mux,
	}
}

func (h *Hub) Run() {
	for {
		select {
		case client := <-h.Register:
			h.mu.Lock()
			h.Clients[client] = true
			h.mu.Unlock()
		case client := <-h.Unregister:
			h.mu.Lock()
			if _, ok := h.Clients[client]; ok {
				delete(h.Clients, client)
				close(client.Send)
			}
			h.mu.Unlock()
		case message := <-h.Broadcast:
			h.mu.Lock()
			for client := range h.Clients {
				select {
				case client.Send <- message:
				default:
					close(client.Send)
					delete(h.Clients, client)
				}
			}
			h.mu.Unlock()
		}
	}
}

func (s *Server) Start() {
	go s.Hub_.Run()
	go func() {
		http.ListenAndServe(s.Addr, s.Mux_)
	}()
}

func (h *Hub) BroadcastToSymbol(symbol string, msg []byte) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if subs, ok := h.SymbolSubs[symbol]; ok {
		for client := range subs {
			select {
			case client.Send <- msg:
			default:
			}
		}
	}
}

func (h *Hub) Broadcast(msg []byte) {
	h.mu.Lock()
	defer h.mu.Unlock()
	for client := range h.Clients {
		select {
		case client.Send <- msg:
		default:
		}
	}
}

func NewHub() *Hub {
	return &Hub{
		Clients:    make(map[*Client]bool),
		Broadcast:  make(chan []byte, 1000),
		Register:   make(chan *Client, 100),
		Unregister: make(chan *Client, 100),
		SymbolSubs: make(map[string]map[*Client]bool),
	}
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	upgrader := websocket.Upgrader{
		ReadBufferSize:  4096,
		WriteBufferSize: 4096,
		CheckOrigin: func(r *http.Request) bool { return true },
	}
	conn, err := upgrader.Upgrade(w, r, nil)
	if err != nil {
		return
	}
	client := &Client{
		Hub:    s.Hub_,
		Conn:   conn,
		Send:   make(chan []byte, 256),
		Addr:   r.RemoteAddr,
		Symbols: make(map[string]bool),
	}
	s.Hub_.Register <- client
	go writePump(client)
	go readPump(client)
}

func writePump(c *Client) {
	defer c.Conn.Close()
	for msg := range c.Send {
		c.Conn.WriteMessage(websocket.TextMessage, msg)
	}
}

func readPump(c *Client) {
	defer func() {
		c.Hub.Unregister <- c
		c.Conn.Close()
	}()
	for {
		_, _, err := c.Conn.ReadMessage()
		if err != nil {
			break
		}
	}
}

func (h *Hub) SubscribeSymbol(client *Client, symbol string) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if _, ok := h.SymbolSubs[symbol]; !ok {
		h.SymbolSubs[symbol] = make(map[*Client]bool)
	}
	h.SymbolSubs[symbol][client] = true
}

func (s *Server) Hub() *Hub { return s.Hub_ }