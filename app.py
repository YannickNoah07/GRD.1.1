import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
import bcrypt
from datetime import datetime
import os
from PIL import Image, ImageTk, ExifTags, ImageDraw, ImageFont
import traceback
import base64
from io import BytesIO
import sys
import json

class LavsecGuardApp:
    DB_VERSION = "1.0"  # Version actuelle de la base de données
    
    def __init__(self, root):
        self.root = root
        self.root.title("LAVSEC Sarl - LAGACY VISION SERVICES COMPANY")
        self.root.geometry("1300x850")
        self.root.resizable(True, True)

        self.current_user_id = None
        self.current_user_name = None
        self.current_user_role = None
        self.current_agent_id = None
        self.current_agent_type = None  # Nouveau: type d'agent (terrain/superviseur)

        # Determine the path for the database file
        if getattr(sys, 'frozen', False):
            bundle_dir = sys._MEIPASS
            self.db_name = os.path.join(os.path.expanduser("~"), "lavsec_guard_db.db")
            self.version_file = os.path.join(os.path.expanduser("~"), "lavsec_guard_version.json")
        else:
            self.db_name = 'lavsec_guard_db.db'
            self.version_file = 'lavsec_guard_version.json'

        self.conn = None
        self.cursor = None

        # Mapping des noms de colonnes ID pour chaque table
        self.pk_columns = {
            "utilisateurs": "id_utilisateur",
            "agents": "id_agent",
            "clients": "id_client",
            "sites_gardiennage": "id_site",
            "affectations": "id_affectation",
            "incidents": "id_incident",
            "equipements": "id_equipement",
            "affectation_equipement": "id_affectation_equipement",
            "rapports_journaliers": "id_rapport"
        }

        self.init_db()
        self.apply_styles()
        self.load_images()
        self.create_login_frame()

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def get_installed_db_version(self):
        """Récupère la version de la base installée depuis le fichier de version"""
        if not os.path.exists(self.version_file):
            return "0.0"
            
        try:
            with open(self.version_file, 'r') as f:
                version_data = json.load(f)
                return version_data.get('version', "0.0")
        except:
            return "0.0"

    def save_installed_db_version(self):
        """Sauvegarde la version actuelle de la base de données"""
        version_data = {'version': self.DB_VERSION}
        with open(self.version_file, 'w') as f:
            json.dump(version_data, f)
        print(f"Version de la base sauvegardée: {self.DB_VERSION}")

    def on_closing(self):
        """Closes the database connection before exiting the application."""
        if self.conn:
            self.conn.close()
            print("Database connection closed.")
        self.root.destroy()

    def init_db(self):
        """Initializes and updates the database schema while preserving data."""
        try:
            # Connect to the database (creates if not exists)
            self.conn = sqlite3.connect(self.db_name)
            self.cursor = self.conn.cursor()
            self.cursor.execute("PRAGMA foreign_keys = ON;")
            
            # Get installed version
            installed_version = self.get_installed_db_version()
            print(f"Installed DB version: {installed_version}, Current version: {self.DB_VERSION}")
            
            # Create tables if they don't exist
            self.create_tables()
            
            # Apply updates if needed
            if installed_version != self.DB_VERSION:
                self.apply_db_updates(installed_version)
                self.save_installed_db_version()
                print(f"Database updated from version {installed_version} to {self.DB_VERSION}")
            
            # Create triggers
            self.create_triggers()

            # Check if the users table is empty before adding the default user
            self.cursor.execute("SELECT COUNT(*) FROM utilisateurs")
            if self.cursor.fetchone()[0] == 0:
                self.add_user_to_db("admin", "admin@lavsec.com", "adminpass", "admin")
                print("Default administrator user 'admin' created with password 'adminpass'.")
            else:
                print("Existing users detected, no default user added.")

        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Error initializing database: {e}")
            if self.conn:
                self.conn.close()
            exit()

    def create_tables(self):
        """Creates tables if they don't exist"""
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS utilisateurs (
                id_utilisateur INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                mot_de_passe TEXT NOT NULL,
                role TEXT NOT NULL -- 'admin', 'manager', 'agent_superviseur'
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS agents (
                id_agent INTEGER PRIMARY KEY AUTOINCREMENT,
                matricule TEXT UNIQUE NOT NULL,
                nom_complet TEXT NOT NULL,
                contact TEXT,
                adresse TEXT,
                qualifications TEXT, -- e.g., 'Port d'arme', 'Premiers secours'
                statut TEXT NOT NULL DEFAULT 'Actif', -- 'Actif', 'Inactif', 'En congé'
                photo_data TEXT, -- Store Base64 encoded image data
                type_agent TEXT NOT NULL DEFAULT 'Agent de terrain' -- 'Agent de terrain', 'Agent superviseur'
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS clients (
                id_client INTEGER PRIMARY KEY AUTOINCREMENT,
                nom_client TEXT NOT NULL,
                contact TEXT,
                adresse TEXT,
                type_activite TEXT -- e.g., 'Résidentiel', 'Commercial', 'Industriel'
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS sites_gardiennage (
                id_site INTEGER PRIMARY KEY AUTOINCREMENT,
                nom_site TEXT NOT NULL,
                adresse TEXT NOT NULL,
                type_site TEXT, -- e.g., 'Résidence', 'Bureau', 'Usine', 'Magasin'
                details_acces TEXT,
                id_client INTEGER NOT NULL,
                FOREIGN KEY (id_client) REFERENCES clients(id_client) ON DELETE CASCADE,
                UNIQUE(id_client, nom_site)
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS affectations (
                id_affectation INTEGER PRIMARY KEY AUTOINCREMENT,
                id_agent INTEGER NOT NULL,
                id_site INTEGER NOT NULL,
                date_debut TEXT NOT NULL, -- YYYY-MM-DD
                date_fin TEXT NOT NULL,   -- YYYY-MM-DD
                heure_debut TEXT NOT NULL, -- HH:MM
                heure_fin TEXT NOT NULL,   -- HH:MM
                notes TEXT,
                statut TEXT NOT NULL DEFAULT 'Planifie' -- 'Planifie', 'En cours', 'Termine', 'Annule'
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS incidents (
                id_incident INTEGER PRIMARY KEY AUTOINCREMENT,
                id_site INTEGER NOT NULL,
                date_incident TEXT NOT NULL, -- YYYY-MM-DD HH:MM:SS
                type_incident TEXT NOT NULL, -- e.g., 'Vol', 'Vandalisme', 'Agression', 'Intrusion', 'Autre'
                description TEXT NOT NULL,
                gravite TEXT, -- 'Faible', 'Moyenne', 'Haute'
                id_agent_rapporteur INTEGER,
                statut TEXT NOT NULL DEFAULT 'Ouvert', -- 'Ouvert', 'En cours', 'Ferme'
                FOREIGN KEY (id_site) REFERENCES sites_gardiennage(id_site) ON DELETE CASCADE,
                FOREIGN KEY (id_agent_rapporteur) REFERENCES agents(id_agent) ON DELETE SET NULL
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS equipements (
                id_equipement INTEGER PRIMARY KEY AUTOINCREMENT,
                nom_equipement TEXT NOT NULL,
                type_equipement TEXT, -- e.g., 'Radio', 'Tenue', 'Bottes', 'Lampe torche'
                quantite_stock INTEGER NOT NULL DEFAULT 0,
                description TEXT
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS affectation_equipement (
                id_affectation_equipement INTEGER PRIMARY KEY AUTOINCREMENT,
                id_equipement INTEGER NOT NULL,
                id_agent INTEGER, -- Can be assigned to an agent
                id_site INTEGER, -- Can be assigned to a site
                date_affectation TEXT NOT NULL, -- YYYY-MM-DD HH:MM:SS
                date_retour TEXT, -- YYYY-MM-DD HH:MM:SS (NULL if not returned)
                notes TEXT,
                FOREIGN KEY (id_equipement) REFERENCES equipements(id_equipement) ON DELETE CASCADE,
                FOREIGN KEY (id_agent) REFERENCES agents(id_agent) ON DELETE SET NULL,
                FOREIGN KEY (id_site) REFERENCES sites_gardiennage(id_site) ON DELETE SET NULL,
                CHECK ((id_agent IS NOT NULL AND id_site IS NULL) OR (id_agent IS NULL AND id_site IS NOT NULL))
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS rapports_journaliers (
                id_rapport INTEGER PRIMARY KEY AUTOINCREMENT,
                id_agent INTEGER NOT NULL,
                id_site INTEGER NOT NULL,
                date_rapport TEXT NOT NULL, -- YYYY-MM-DD
                heure_debut TEXT NOT NULL, -- HH:MM
                heure_fin TEXT NOT NULL,   -- HH:MM
                activites_effectuees TEXT NOT NULL,
                observations TEXT,
                id_superviseur INTEGER, -- Nouveau: superviseur qui crée le rapport
                FOREIGN KEY (id_agent) REFERENCES agents(id_agent) ON DELETE CASCADE,
                FOREIGN KEY (id_site) REFERENCES sites_gardiennage(id_site) ON DELETE CASCADE,
                FOREIGN KEY (id_superviseur) REFERENCES agents(id_agent) ON DELETE SET NULL
            )
        ''')
        
        self.conn.commit()

    def create_triggers(self):
        """Creates database triggers"""
        self.cursor.execute('''
            CREATE TRIGGER IF NOT EXISTS decrease_equip_stock_on_assign
            AFTER INSERT ON affectation_equipement
            FOR EACH ROW
            BEGIN
                UPDATE equipements
                SET quantite_stock = quantite_stock - 1
                WHERE id_equipement = NEW.id_equipement AND quantite_stock > 0;
            END;
        ''')
        
        self.cursor.execute('''
            CREATE TRIGGER IF NOT EXISTS increase_equip_stock_on_return
            AFTER UPDATE OF date_retour ON affectation_equipement
            FOR EACH ROW
            WHEN NEW.date_retour IS NOT NULL AND OLD.date_retour IS NULL
            BEGIN
                UPDATE equipements
                SET quantite_stock = quantite_stock + 1
                WHERE id_equipement = NEW.id_equipement;
            END;
        ''')
        
        self.cursor.execute('''
            CREATE TRIGGER IF NOT EXISTS check_equip_stock_before_assign
            BEFORE INSERT ON affectation_equipement
            FOR EACH ROW
            BEGIN
                SELECT RAISE(ABORT, 'Stock insuffisant pour cet équipement.')
                FROM equipements
                WHERE id_equipement = NEW.id_equipement AND quantite_stock <= 0;
            END;
        ''')
        
        self.conn.commit()

    def apply_db_updates(self, installed_version):
        """Applies incremental database updates while preserving data"""
        try:
            # Update from version 0.0 (initial) to 1.0
            if installed_version == "0.0":
                # Add missing columns to agents table
                self.cursor.execute("PRAGMA table_info(agents)")
                columns = [info[1] for info in self.cursor.fetchall()]
                
                if 'photo_data' not in columns:
                    self.cursor.execute("ALTER TABLE agents ADD COLUMN photo_data TEXT")
                    print("Added 'photo_data' column to 'agents' table.")
                
                if 'type_agent' not in columns:
                    self.cursor.execute("ALTER TABLE agents ADD COLUMN type_agent TEXT NOT NULL DEFAULT 'Agent de terrain'")
                    print("Added 'type_agent' column to 'agents' table.")
                
                # Add any other missing columns to other tables
                # ...
                
                self.conn.commit()
            
            # Add future updates here when DB_VERSION changes
            # Example for version 1.1:
            # if installed_version < "1.1":
            #     self.cursor.execute("ALTER TABLE clients ADD COLUMN new_column TEXT")
            #     self.conn.commit()
            
            print(f"Database updated from version {installed_version} to {self.DB_VERSION}")
        
        except sqlite3.Error as e:
            messagebox.showerror("Database Update Error", f"Error updating database: {e}")
            self.conn.rollback()

    def apply_styles(self):
        """Applies Tkinter styles matching LAVSEC Sarl branding (blue, white, grey)."""
        s = ttk.Style()
        s.theme_use('clam')
        LAVSEC_BLUE = '#007BFF'
        LAVSEC_DARK_BLUE = '#0056b3'
        LAVSEC_LIGHT_GREY = '#F8F9FA'
        LAVSEC_MEDIUM_GREY = '#E9ECEF'
        LAVSEC_TEXT_COLOR = '#343A40'
        LAVSEC_ACCENT_GOLD = '#FFD700'

        s.configure('TFrame', background=LAVSEC_LIGHT_GREY)
        s.configure('TLabel', background=LAVSEC_LIGHT_GREY, foreground=LAVSEC_TEXT_COLOR, font=('Arial', 10))
        s.configure('TEntry', fieldbackground="white", foreground=LAVSEC_TEXT_COLOR, font=('Arial', 10))
        s.configure('TCheckbutton', background=LAVSEC_LIGHT_GREY, foreground=LAVSEC_TEXT_COLOR)
        s.configure('TRadiobutton', background=LAVSEC_LIGHT_GREY, foreground=LAVSEC_TEXT_COLOR)
        s.configure('TMenubutton', background=LAVSEC_BLUE, foreground="white", font=('Arial', 10, 'bold'))
        s.configure('TButton', background=LAVSEC_BLUE, foreground="white", font=('Arial', 10, 'bold'), borderwidth=1, focusthickness=3, focuscolor=LAVSEC_ACCENT_GOLD)
        s.map('TButton', background=[('active', LAVSEC_DARK_BLUE)], foreground=[('active', "white")])
        s.configure('Treeview.Heading', background=LAVSEC_BLUE, foreground="white", font=('Arial', 10, 'bold'))
        s.configure('Treeview', background="white", fieldbackground="white", foreground=LAVSEC_TEXT_COLOR, font=('Arial', 9))
        s.map('Treeview', background=[('selected', LAVSEC_MEDIUM_GREY)], foreground=[('selected', LAVSEC_TEXT_COLOR)])
        s.configure('TLabelframe', background=LAVSEC_LIGHT_GREY, foreground=LAVSEC_BLUE, font=('Arial', 12, 'bold'))
        s.configure('TLabelframe.Label', background=LAVSEC_LIGHT_GREY, foreground=LAVSEC_BLUE, font=('Arial', 12, 'bold'))
        s.configure('Vertical.TScrollbar', background=LAVSEC_BLUE, troughcolor=LAVSEC_LIGHT_GREY, bordercolor=LAVSEC_BLUE, arrowcolor="white")
        s.configure('Horizontal.TScrollbar', background=LAVSEC_BLUE, troughcolor=LAVSEC_LIGHT_GREY, bordercolor=LAVSEC_BLUE, arrowcolor="white")

    def load_images(self):
        """Loads application images (icon and logo)."""
        self.app_icon = None
        self.app_logo = None
        try:
            if getattr(sys, 'frozen', False):
                base_path = sys._MEIPASS
            else:
                base_path = os.path.dirname(__file__)

            icon_path = os.path.join(base_path, "lavsec_icon.png")
            if os.path.exists(icon_path):
                icon_image = Image.open(icon_path)
                self.app_icon = ImageTk.PhotoImage(icon_image)
                self.root.iconphoto(False, self.app_icon)
            else:
                print(f"Warning: lavsec_icon.png not found at {icon_path}")

            logo_path = os.path.join(base_path, "lavsec_logo.png")
            if os.path.exists(logo_path):
                logo_image = Image.open(logo_path)
                try:
                    for orientation in ExifTags.TAGS.keys():
                        if ExifTags.TAGS[orientation] == 'Orientation':
                            break
                    exif = logo_image._getexif()
                    if exif is not None:
                        orientation_value = exif.get(orientation)
                        if orientation_value == 3:
                            logo_image = logo_image.rotate(180, expand=True)
                        elif orientation_value == 6:
                            logo_image = logo_image.rotate(-90, expand=True)
                        elif orientation_value == 8:
                            logo_image = logo_image.rotate(90, expand=True)
                except (AttributeError, KeyError, IndexError, TypeError):
                    pass
                logo_image = logo_image.resize((300, 250), Image.LANCZOS)
                self.app_logo = ImageTk.PhotoImage(logo_image)
            else:
                print(f"Warning: lavsec_logo.png not found at {logo_path}")

        except Exception as e:
            print(f"Error loading images: {e}")
            messagebox.showwarning("Image Load Error", "Could not load application images. Please ensure 'lavsec_icon.png' and 'lavsec_logo.png' are in the same directory as the script.")

    def _get_placeholder_image(self, size=(150, 150)):
        """Creates a simple placeholder image (grey square with text)."""
        img = Image.new('RGB', size, color = '#CCCCCC')
        d = ImageDraw.Draw(img)
        text = "No Photo"
        try:
            font = ImageFont.truetype("arial.ttf", 16)
        except IOError:
            font = ImageFont.load_default()
        text_bbox = d.textbbox((0,0), text, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]
        x = (size[0] - text_width) / 2
        y = (size[1] - text_height) / 2
        d.text((x, y), text, fill=(0,0,0), font=font)
        return ImageTk.PhotoImage(img)

    def _display_image_from_base64(self, base64_data, target_label, size=(150, 150)):
        """
        Decodes base64 image data, resizes it, and displays it on a Tkinter Label.
        If base64_data is None or invalid, displays a placeholder.
        """
        try:
            if base64_data and base64_data.strip():
                image_bytes = base64.b64decode(base64_data)
                img = Image.open(BytesIO(image_bytes))
                try:
                    for orientation in ExifTags.TAGS.keys():
                        if ExifTags.TAGS[orientation] == 'Orientation':
                            break
                    exif = img._getexif()
                    if exif is not None:
                        orientation_value = exif.get(orientation)
                        if orientation_value == 3:
                            img = img.rotate(180, expand=True)
                        elif orientation_value == 6:
                            img = img.rotate(-90, expand=True)
                        elif orientation_value == 8:
                            img = img.rotate(90, expand=True)
                except (AttributeError, KeyError, IndexError, TypeError):
                    pass
                img.thumbnail(size, Image.LANCZOS)
                photo = ImageTk.PhotoImage(img)
                target_label.config(image=photo)
                target_label.image = photo
            else:
                placeholder_photo = self._get_placeholder_image(size)
                target_label.config(image=placeholder_photo)
                target_label.image = placeholder_photo
        except Exception as e:
            print(f"Error displaying image from Base64: {e}")
            placeholder_photo = self._get_placeholder_image(size)
            target_label.config(image=placeholder_photo)
            target_label.image = placeholder_photo

    def select_agent_photo(self, image_var, image_label):
        """
        Opens a file dialog for image selection, converts to Base64,
        and updates the image_var and image_label.
        """
        file_path = filedialog.askopenfilename(
            title="Sélectionner une photo d'agent",
            filetypes=[("Fichiers image", "*.png *.jpg *.jpeg *.gif"), ("Tous les fichiers", "*.*")]
        )
        if file_path:
            try:
                with open(file_path, "rb") as image_file:
                    encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
                image_var.set(encoded_string)
                self._display_image_from_base64(encoded_string, image_label)
            except Exception as e:
                messagebox.showerror("Erreur de fichier", f"Impossible de charger l'image: {e}")
                image_var.set("")
                self._display_image_from_base64(None, image_label)

    def create_login_frame(self):
        """Creates the login interface for the application."""
        for widget in self.root.winfo_children():
            widget.destroy()

        self.login_frame = ttk.Frame(self.root, padding="30 30 30 30", style='TFrame')
        self.login_frame.pack(expand=True, fill='both')

        self.login_frame.grid_rowconfigure(0, weight=1)
        self.login_frame.grid_rowconfigure(6, weight=1)
        self.login_frame.grid_columnconfigure(0, weight=1)
        self.login_frame.grid_columnconfigure(2, weight=1)

        if self.app_logo:
            logo_label = ttk.Label(self.login_frame, image=self.app_logo, style='TLabel')
            logo_label.grid(row=0, column=1, pady=(0, 20), sticky="n")
        else:
            company_name_label = ttk.Label(self.login_frame, text="LAVSEC Sarl", font=('Arial', 24, 'bold'), foreground='#007BFF')
            company_name_label.grid(row=0, column=1, pady=(0, 10), sticky="n")
            slogan_label = ttk.Label(self.login_frame, text="LAGACY VISION SERVICES COMPANY", font=('Arial', 12, 'italic'), foreground='#343A40')
            slogan_label.grid(row=1, column=1, pady=(0, 30), sticky="n")

        ttk.Label(self.login_frame, text="Nom d'utilisateur:", style='TLabel').grid(row=2, column=1, sticky='w', pady=(10, 2))
        self.username_entry = ttk.Entry(self.login_frame, width=40, font=('Arial', 11))
        self.username_entry.grid(row=3, column=1, pady=(2, 10), sticky='ew')
        self.username_entry.focus_set()

        ttk.Label(self.login_frame, text="Mot de passe:", style='TLabel').grid(row=4, column=1, sticky='w', pady=(5, 2))
        self.password_entry = ttk.Entry(self.login_frame, show="*", width=40, font=('Arial', 11))
        self.password_entry.grid(row=5, column=1, pady=(2, 5), sticky='ew')

        self.login_button = ttk.Button(self.login_frame, text="Se connecter", command=self.authenticate_user, style='TButton')
        self.login_button.grid(row=6, column=1, pady=20, sticky='ew')

        self.password_entry.bind('<Return>', lambda event=None: self.authenticate_user())
        self.username_entry.bind('<Return>', lambda event=None: self.password_entry.focus_set())

    def add_user_to_db(self, nom, email, mot_de_passe, role):
        """Adds a new user to the database with a hashed password."""
        hashed_password = bcrypt.hashpw(mot_de_passe.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        try:
            self.cursor.execute("INSERT INTO utilisateurs (nom, email, mot_de_passe, role) VALUES (?, ?, ?, ?)",
                                (nom, email, hashed_password, role))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            messagebox.showerror("Erreur", "Le nom d'utilisateur ou l'email existe déjà.")
            return False
        except sqlite3.Error as e:
            messagebox.showerror("Erreur Base de Données", f"Erreur lors de l'ajout de l'utilisateur: {e}")
            return False

    def authenticate_user(self):
        """Authenticates the user based on provided credentials."""
        username = self.username_entry.get()
        password = self.password_entry.get()

        if not username or not password:
            messagebox.showwarning("Erreur de connexion", "Veuillez entrer le nom d'utilisateur et le mot de passe.")
            return

        try:
            self.cursor.execute("SELECT id_utilisateur, nom, mot_de_passe, role FROM utilisateurs WHERE nom = ?", (username,))
            user_data = self.cursor.fetchone()

            if user_data:
                user_id, stored_username, hashed_password, role = user_data
                if bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8')):
                    self.current_user_id = user_id
                    self.current_user_name = stored_username
                    self.current_user_role = role
                    
                    # Get agent ID if user is an agent_superviseur
                    if role == 'agent_superviseur':
                        self.cursor.execute("SELECT id_agent, type_agent FROM agents WHERE nom_complet = ?", (stored_username,))
                        agent_data = self.cursor.fetchone()
                        if agent_data:
                            self.current_agent_id = agent_data[0]
                            self.current_agent_type = agent_data[1]
                        else:
                            messagebox.showerror("Erreur", "Aucun agent superviseur correspondant à cet utilisateur.")
                            return
                    else:
                        self.current_agent_id = None
                        self.current_agent_type = None
                    
                    messagebox.showinfo("Connexion réussie", f"Bienvenue, {stored_username} ({role})!")
                    self.create_main_app_frame()
                else:
                    messagebox.showerror("Erreur de connexion", "Mot de passe incorrect.")
            else:
                messagebox.showerror("Erreur de connexion", "Nom d'utilisateur introuvable.")
        except sqlite3.Error as e:
            messagebox.showerror("Erreur Base de Données", f"Erreur lors de l'authentification: {e}")
        except Exception as e:
            messagebox.showerror("Erreur", f"Une erreur inattendue est survenue: {e}")

    def create_main_app_frame(self):
        """Creates the main application interface after successful login."""
        for widget in self.root.winfo_children():
            widget.destroy()

        self.main_frame = ttk.Frame(self.root, style='TFrame')
        self.main_frame.pack(expand=True, fill='both')

        # Top Bar
        top_bar = ttk.Frame(self.main_frame, style='TFrame', padding="10 10 10 10")
        top_bar.pack(fill='x', side='top')
        top_bar.columnconfigure(0, weight=1)
        top_bar.columnconfigure(1, weight=1)

        company_label = ttk.Label(top_bar, text="LAVSEC Sarl - LAGACY VISION SERVICES COMPANY",
                                  font=('Arial', 18, 'bold'), foreground='#007BFF')
        company_label.grid(row=0, column=0, sticky='w')

        user_info_label = ttk.Label(top_bar, text=f"Utilisateur: {self.current_user_name} ({self.current_user_role.capitalize()})",
                                    font=('Arial', 10, 'bold'), foreground='#343A40')
        user_info_label.grid(row=0, column=1, sticky='e')

        logout_button = ttk.Button(top_bar, text="Déconnexion", command=self.create_login_frame, style='TButton')
        logout_button.grid(row=0, column=2, padx=(10,0), sticky='e')

        # Sidebar Navigation
        self.sidebar = ttk.Frame(self.main_frame, width=200, style='TFrame', relief='raised')
        self.sidebar.pack(fill='y', side='left', padx=10, pady=10)
        self.sidebar.pack_propagate(False)

        ttk.Label(self.sidebar, text="Navigation", font=('Arial', 14, 'bold'), foreground='#007BFF').pack(pady=10)

        # Navigation buttons based on user role
        nav_buttons_data = [
            ("Accueil", self.show_dashboard),
            ("Gérer Agents", lambda: self.show_management_frame("agents")),
            ("Gérer Clients", lambda: self.show_management_frame("clients")),
            ("Gérer Sites", lambda: self.show_management_frame("sites_gardiennage")),
            ("Gérer Affectations", lambda: self.show_management_frame("affectations")),
            ("Gérer Incidents", lambda: self.show_management_frame("incidents")),
            ("Gérer Équipements", lambda: self.show_management_frame("equipements")),
            ("Gérer Rapports", lambda: self.show_management_frame("rapports_journaliers")),
            ("Rapports & Statistiques", self.show_reports_frame),
            ("Gestion Utilisateurs", lambda: self.show_management_frame("utilisateurs"))
        ]

        for text, command in nav_buttons_data:
            if self.current_user_role == 'admin':
                btn = ttk.Button(self.sidebar, text=text, command=command, style='TButton')
                btn.pack(fill='x', pady=5, padx=10)
            elif self.current_user_role == 'manager' and text not in ["Accueil", "Gestion Utilisateurs"]:
                btn = ttk.Button(self.sidebar, text=text, command=command, style='TButton')
                btn.pack(fill='x', pady=5, padx=10)
            elif self.current_user_role == 'agent_superviseur' and text in ["Gérer Rapports", "Rapports & Statistiques"]:
                btn = ttk.Button(self.sidebar, text=text, command=command, style='TButton')
                btn.pack(fill='x', pady=5, padx=10)

        # Dynamic Content Area
        self.content_frame = ttk.Frame(self.main_frame, style='TFrame')
        self.content_frame.pack(expand=True, fill='both', side='right', padx=10, pady=10)

        # Show appropriate initial view based on role
        if self.current_user_role == 'admin':
            self.show_dashboard()
        elif self.current_user_role == 'manager':
            self.show_manager_dashboard()
        elif self.current_user_role == 'agent_superviseur':  # agent superviseur
            self.show_agent_superviseur_dashboard()

    def show_agent_superviseur_dashboard(self):
        """Displays the agent supervisor dashboard with report management."""
        self.clear_content_frame()
        dashboard_frame = ttk.Frame(self.content_frame, style='TFrame', padding="20")
        dashboard_frame.pack(expand=True, fill='both')

        ttk.Label(dashboard_frame, text=f"Espace Superviseur - {self.current_user_name}", 
                  font=('Arial', 24, 'bold'), foreground='#007BFF').pack(pady=(0, 20))
        ttk.Label(dashboard_frame, text="Bienvenue dans votre espace de supervision. Vous pouvez créer et consulter les rapports des agents.",
                  font=('Arial', 12), foreground='#343A40').pack(pady=(0, 30))

        # Create New Report Button
        report_button_frame = ttk.Frame(dashboard_frame, style='TFrame')
        report_button_frame.pack(pady=20)
        
        new_report_btn = ttk.Button(report_button_frame, text="Créer un Nouveau Rapport", 
                                    command=lambda: self.open_add_edit_form("rapports_journaliers", False),
                                    style='TButton')
        new_report_btn.pack(pady=10, padx=20, ipadx=20, ipady=10)

        # Recent Reports Section
        reports_frame = ttk.LabelFrame(dashboard_frame, text="Rapports Récents", style='TLabelframe', padding="15")
        reports_frame.pack(fill='both', expand=True, pady=20)

        try:
            # Get all reports created by this supervisor
            self.cursor.execute("""
                SELECT R.id_rapport, A.nom_complet, S.nom_site, R.date_rapport, R.heure_debut, R.heure_fin 
                FROM rapports_journaliers R
                JOIN agents A ON R.id_agent = A.id_agent
                JOIN sites_gardiennage S ON R.id_site = S.id_site
                WHERE R.id_superviseur = ?
                ORDER BY R.date_rapport DESC, R.heure_debut DESC
                LIMIT 10
            """, (self.current_agent_id,))
            reports = self.cursor.fetchall()

            if reports:
                # Create treeview for reports
                tree = ttk.Treeview(reports_frame, columns=("ID", "Agent", "Site", "Date", "Début", "Fin"), show="headings", style='Treeview')
                tree.heading("ID", text="ID")
                tree.heading("Agent", text="Agent")
                tree.heading("Site", text="Site")
                tree.heading("Date", text="Date")
                tree.heading("Début", text="Heure Début")
                tree.heading("Fin", text="Heure Fin")
                
                tree.column("ID", width=50, anchor=tk.CENTER)
                tree.column("Agent", width=150, anchor=tk.W)
                tree.column("Site", width=150, anchor=tk.W)
                tree.column("Date", width=100, anchor=tk.CENTER)
                tree.column("Début", width=80, anchor=tk.CENTER)
                tree.column("Fin", width=80, anchor=tk.CENTER)
                
                vsb = ttk.Scrollbar(reports_frame, orient="vertical", command=tree.yview, style='Vertical.TScrollbar')
                tree.configure(yscrollcommand=vsb.set)
                
                tree.pack(side='left', fill='both', expand=True)
                vsb.pack(side='right', fill='y')
                
                for report in reports:
                    tree.insert("", tk.END, values=report)
            else:
                ttk.Label(reports_frame, text="Vous n'avez encore créé aucun rapport.").pack(pady=20)
                
        except sqlite3.Error as e:
            messagebox.showerror("Erreur DB", f"Erreur lors du chargement des rapports: {e}")
            ttk.Label(reports_frame, text="Erreur de chargement des rapports.", foreground='red').pack(pady=20)

    def show_manager_dashboard(self):
        """Displays the manager-specific dashboard with activity overview."""
        self.clear_content_frame()
        dashboard_frame = ttk.Frame(self.content_frame, style='TFrame', padding="20")
        dashboard_frame.pack(expand=True, fill='both')

        ttk.Label(dashboard_frame, text=f"Espace Manager - {self.current_user_name}", 
                  font=('Arial', 24, 'bold'), foreground='#007BFF').pack(pady=(0, 20))
        ttk.Label(dashboard_frame, text="Bienvenue dans votre espace de gestion. Vous pouvez superviser les activités ici.",
                  font=('Arial', 12), foreground='#343A40').pack(pady=(0, 30))

        # Stats Section
        stats_frame = ttk.LabelFrame(dashboard_frame, text="Statistiques Rapides", style='TLabelframe', padding="15")
        stats_frame.pack(fill='x', pady=20)

        try:
            self.cursor.execute("SELECT COUNT(*) FROM agents WHERE statut = 'Actif'")
            active_agents = self.cursor.fetchone()[0]
            
            self.cursor.execute("SELECT COUNT(*) FROM incidents WHERE statut = 'Ouvert'")
            open_incidents = self.cursor.fetchone()[0]
            
            self.cursor.execute("SELECT COUNT(*) FROM affectations WHERE statut = 'En cours'")
            current_assignments = self.cursor.fetchone()[0]
            
            self.cursor.execute("SELECT COUNT(*) FROM rapports_journaliers WHERE date_rapport = date('now')")
            today_reports = self.cursor.fetchone()[0]

            ttk.Label(stats_frame, text=f"Agents Actifs: {active_agents}", 
                      font=('Arial', 11, 'bold'), foreground='#007BFF').grid(row=0, column=0, sticky='w', pady=5, padx=10)
            ttk.Label(stats_frame, text=f"Incidents Ouverts: {open_incidents}", 
                      font=('Arial', 11, 'bold'), foreground='#007BFF').grid(row=0, column=1, sticky='w', pady=5, padx=10)
            ttk.Label(stats_frame, text=f"Affectations en Cours: {current_assignments}", 
                      font=('Arial', 11, 'bold'), foreground='#007BFF').grid(row=1, column=0, sticky='w', pady=5, padx=10)
            ttk.Label(stats_frame, text=f"Rapports Aujourd'hui: {today_reports}", 
                      font=('Arial', 11, 'bold'), foreground='#007BFF').grid(row=1, column=1, sticky='w', pady=5, padx=10)

        except sqlite3.Error as e:
            messagebox.showerror("Erreur DB", f"Erreur lors du chargement des statistiques: {e}")
            ttk.Label(stats_frame, text="Erreur de chargement des statistiques.", foreground='red').grid(row=0, column=0, columnspan=2)

        # Recent Reports Section
        reports_frame = ttk.LabelFrame(dashboard_frame, text="Rapports Récents", style='TLabelframe', padding="15")
        reports_frame.pack(fill='both', expand=True, pady=20)

        try:
            self.cursor.execute("""
                SELECT R.id_rapport, A.nom_complet, S.nom_site, R.date_rapport, R.heure_debut, R.heure_fin 
                FROM rapports_journaliers R
                JOIN agents A ON R.id_agent = A.id_agent
                JOIN sites_gardiennage S ON R.id_site = S.id_site
                ORDER BY R.date_rapport DESC, R.heure_debut DESC
                LIMIT 10
            """)
            reports = self.cursor.fetchall()

            if reports:
                tree = ttk.Treeview(reports_frame, columns=("ID", "Agent", "Site", "Date", "Début", "Fin"), show="headings", style='Treeview')
                tree.heading("ID", text="ID")
                tree.heading("Agent", text="Agent")
                tree.heading("Site", text="Site")
                tree.heading("Date", text="Date")
                tree.heading("Début", text="Heure Début")
                tree.heading("Fin", text="Heure Fin")
                
                tree.column("ID", width=50, anchor=tk.CENTER)
                tree.column("Agent", width=150, anchor=tk.W)
                tree.column("Site", width=150, anchor=tk.W)
                tree.column("Date", width=100, anchor=tk.CENTER)
                tree.column("Début", width=80, anchor=tk.CENTER)
                tree.column("Fin", width=80, anchor=tk.CENTER)
                
                vsb = ttk.Scrollbar(reports_frame, orient="vertical", command=tree.yview, style='Vertical.TScrollbar')
                tree.configure(yscrollcommand=vsb.set)
                
                tree.pack(side='left', fill='both', expand=True)
                vsb.pack(side='right', fill='y')
                
                for report in reports:
                    tree.insert("", tk.END, values=report)
            else:
                ttk.Label(reports_frame, text="Aucun rapport disponible.").pack(pady=20)
                
        except sqlite3.Error as e:
            messagebox.showerror("Erreur DB", f"Erreur lors du chargement des rapports: {e}")
            ttk.Label(reports_frame, text="Erreur de chargement des rapports.", foreground='red').pack(pady=20)

    def show_dashboard(self):
        """Displays the main dashboard with an overview for the security agency."""
        self.clear_content_frame()
        dashboard_frame = ttk.Frame(self.content_frame, style='TFrame', padding="20")
        dashboard_frame.pack(expand=True, fill='both')

        ttk.Label(dashboard_frame, text="Tableau de Bord - LAVSEC Sarl", font=('Arial', 24, 'bold'), foreground='#007BFF').pack(pady=(0, 20))
        ttk.Label(dashboard_frame, text="Bienvenue dans le système de gestion de gardiennage de LAVSEC Sarl.", font=('Arial', 12), foreground='#343A40').pack(pady=(0, 10))
        ttk.Label(dashboard_frame, text="LAGACY VISION SERVICES COMPANY", font=('Arial', 10, 'italic'), foreground='#343A40').pack(pady=(0, 30))

        # Quick Stats
        stats_frame = ttk.LabelFrame(dashboard_frame, text="Statistiques Rapides", style='TLabelframe', padding="15")
        stats_frame.pack(fill='x', pady=20)

        try:
            self.cursor.execute("SELECT COUNT(*) FROM agents WHERE statut = 'Actif'")
            active_agents = self.cursor.fetchone()[0]
            self.cursor.execute("SELECT COUNT(*) FROM clients")
            total_clients = self.cursor.fetchone()[0]
            self.cursor.execute("SELECT COUNT(*) FROM sites_gardiennage")
            total_sites = self.cursor.fetchone()[0]
            self.cursor.execute("SELECT COUNT(*) FROM incidents WHERE statut = 'Ouvert'")
            open_incidents = self.cursor.fetchone()[0]

            ttk.Label(stats_frame, text=f"Agents Actifs: {active_agents}", font=('Arial', 11, 'bold'), foreground='#007BFF').grid(row=0, column=0, sticky='w', pady=5, padx=10)
            ttk.Label(stats_frame, text=f"Clients Totaux: {total_clients}", font=('Arial', 11, 'bold'), foreground='#007BFF').grid(row=0, column=1, sticky='w', pady=5, padx=10)
            ttk.Label(stats_frame, text=f"Sites de Gardiennage: {total_sites}", font=('Arial', 11, 'bold'), foreground='#007BFF').grid(row=1, column=0, sticky='w', pady=5, padx=10)
            ttk.Label(stats_frame, text=f"Incidents Ouverts: {open_incidents}", font=('Arial', 11, 'bold'), foreground='#007BFF').grid(row=1, column=1, sticky='w', pady=5, padx=10)

        except sqlite3.Error as e:
            messagebox.showerror("Erreur DB", f"Erreur lors du chargement des statistiques: {e}")
            ttk.Label(stats_frame, text="Erreur de chargement des statistiques.", foreground='red').grid(row=0, column=0, columnspan=2)

        # Recent Activities
        activities_frame = ttk.LabelFrame(dashboard_frame, text="Activités Récentes", style='TLabelframe', padding="15")
        activities_frame.pack(fill='x', pady=20)
        
        try:
            self.cursor.execute("""
                SELECT 'Incident' as type, type_incident, date_incident 
                FROM incidents 
                UNION ALL
                SELECT 'Rapport' as type, activites_effectuees, date_rapport
                FROM rapports_journaliers
                ORDER BY date_incident DESC, date_rapport DESC
                LIMIT 5
            """)
            activities = self.cursor.fetchall()
            
            if activities:
                for i, activity in enumerate(activities):
                    act_type, description, date = activity
                    ttk.Label(activities_frame, 
                             text=f"{date} - [{act_type}] {description[:50]}{'...' if len(description) > 50 else ''}",
                             font=('Arial', 9)).pack(anchor='w', padx=5, pady=2)
            else:
                ttk.Label(activities_frame, text="Aucune activité récente").pack()
        except sqlite3.Error as e:
            ttk.Label(activities_frame, text="Erreur de chargement des activités").pack()

        # Contact Info
        contact_frame = ttk.LabelFrame(dashboard_frame, text="Informations de Contact LAVSEC Sarl", style='TLabelframe', padding="15")
        contact_frame.pack(fill='x', pady=20)

        ttk.Label(contact_frame, text="Contacts Téléphoniques:", font=('Arial', 10, 'bold')).pack(anchor='w')
        ttk.Label(contact_frame, text="+243 998424696 / +243 970105430 / +243 854842222 / +243 999429770").pack(anchor='w')
        ttk.Label(contact_frame, text="E-mail: lavsecsarl@gmail.com", font=('Arial', 10, 'bold')).pack(anchor='w', pady=(10,0))

    def clear_content_frame(self):
        """Clears all widgets from the main content frame."""
        for widget in self.content_frame.winfo_children():
            widget.destroy()

    def show_management_frame(self, table_name):
        """
        Displays a generic management interface for a given table.
        Includes CRUD operations (Create, Read, Update, Delete) and search.
        """
        self.clear_content_frame()
        self.current_table = table_name

        # Check permissions
        if table_name == "utilisateurs" and self.current_user_role != 'admin':
            messagebox.showwarning("Accès Refusé", "Vous n'avez pas les permissions pour gérer les utilisateurs.")
            return

        display_names = {
            "agents": "Gestion des Agents",
            "clients": "Gestion des Clients",
            "sites_gardiennage": "Gestion des Sites de Gardiennage",
            "affectations": "Gestion des Affectations",
            "incidents": "Gestion des Incidents",
            "equipements": "Gestion des Équipements",
            "rapports_journaliers": "Gestion des Rapports Journaliers",
            "utilisateurs": "Gestion des Utilisateurs"
        }
        frame_title = display_names.get(table_name, f"Gestion de {table_name.replace('_', ' ').title()}")

        management_frame = ttk.Frame(self.content_frame, style='TFrame', padding="15")
        management_frame.pack(expand=True, fill='both')

        ttk.Label(management_frame, text=frame_title, font=('Arial', 20, 'bold'), foreground='#007BFF').pack(pady=(0, 15))

        # Search and Filter Section
        search_frame = ttk.LabelFrame(management_frame, text="Recherche et Filtre", style='TLabelframe', padding="10")
        search_frame.pack(fill='x', pady=10)

        ttk.Label(search_frame, text="Rechercher:", style='TLabel').grid(row=0, column=0, padx=5, pady=5)
        self.search_entry = ttk.Entry(search_frame, width=40, font=('Arial', 10))
        self.search_entry.grid(row=0, column=1, padx=5, pady=5, sticky='ew')
        self.search_entry.bind("<KeyRelease>", lambda event: self.filter_treeview(table_name))

        search_frame.columnconfigure(1, weight=1)

        # Treeview Display
        tree_frame = ttk.Frame(management_frame, style='TFrame')
        tree_frame.pack(fill="both", expand=True, pady=10)

        self.tree = ttk.Treeview(tree_frame, style='Treeview')
        self.tree.pack(side='left', fill='both', expand=True)

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview, style='Vertical.TScrollbar')
        vsb.pack(side='right', fill='y')
        self.tree.configure(yscrollcommand=vsb.set)

        hsb = ttk.Scrollbar(management_frame, orient="horizontal", command=self.tree.xview, style='Horizontal.TScrollbar')
        hsb.pack(fill='x')
        self.tree.configure(xscrollcommand=hsb.set)

        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)

        self.load_data_into_treeview(table_name)

        # Action Buttons
        button_frame = ttk.Frame(management_frame, style='TFrame', padding="10")
        button_frame.pack(fill='x', pady=10)

        button_frame.columnconfigure(0, weight=1)

        ttk.Button(button_frame, text="Ajouter", command=lambda: self.open_add_edit_form(table_name), style='TButton').grid(row=0, column=1, padx=5)
        ttk.Button(button_frame, text="Modifier", command=lambda: self.open_add_edit_form(table_name, True), style='TButton').grid(row=0, column=2, padx=5)
        
        # Only admin can delete
        if self.current_user_role == 'admin':
            ttk.Button(button_frame, text="Supprimer", command=lambda: self.delete_selected_item(table_name), style='TButton').grid(row=0, column=3, padx=5)
            
        ttk.Button(button_frame, text="Actualiser", command=lambda: self.load_data_into_treeview(table_name), style='TButton').grid(row=0, column=4, padx=5)

    def load_data_into_treeview(self, table_name, search_query=""):
        """
        Loads data from the specified table into the Treeview.
        Filters data based on a search query across all string columns.
        """
        for i in self.tree.get_children():
            self.tree.delete(i)

        columns_info = {
            "utilisateurs": [("id_utilisateur", "ID"), ("nom", "Nom"), ("email", "Email"), ("role", "Rôle")],
            "agents": [("id_agent", "ID"), ("matricule", "Matricule"), ("nom_complet", "Nom Complet"), ("contact", "Contact"), ("adresse", "Adresse"), ("qualifications", "Qualifications"), ("statut", "Statut"), ("type_agent", "Type Agent")],
            "clients": [("id_client", "ID"), ("nom_client", "Nom Client"), ("contact", "Contact"), ("adresse", "Adresse"), ("type_activite", "Type d'Activité")],
            "sites_gardiennage": [("id_site", "ID"), ("nom_site", "Nom Site"), ("adresse", "Adresse"), ("type_site", "Type Site"), ("details_acces", "Détails Accès"), ("id_client", "ID Client")],
            "affectations": [("id_affectation", "ID"), ("id_agent", "ID Agent"), ("id_site", "ID Site"), ("date_debut", "Date Début"), ("date_fin", "Date Fin"), ("heure_debut", "Heure Début"), ("heure_fin", "Heure Fin"), ("notes", "Notes"), ("statut", "Statut")],
            "incidents": [("id_incident", "ID"), ("id_site", "ID Site"), ("date_incident", "Date Incident"), ("type_incident", "Type"), ("description", "Description"), ("gravite", "Gravité"), ("id_agent_rapporteur", "Agent Rapporteur"), ("statut", "Statut")],
            "equipements": [("id_equipement", "ID"), ("nom_equipement", "Nom Équipement"), ("type_equipement", "Type"), ("quantite_stock", "Quantité Stock"), ("description", "Description")],
            "affectation_equipement": [("id_affectation_equipement", "ID"), ("id_equipement", "ID Équipement"), ("id_agent", "ID Agent"), ("id_site", "ID Site"), ("date_affectation", "Date Affectation"), ("date_retour", "Date Retour"), ("notes", "Notes")],
            "rapports_journaliers": [("id_rapport", "ID"), ("id_agent", "ID Agent"), ("id_site", "ID Site"), ("date_rapport", "Date Rapport"), ("heure_debut", "Heure Début"), ("heure_fin", "Heure Fin"), ("activites_effectuees", "Activités"), ("observations", "Observations"), ("id_superviseur", "ID Superviseur")]
        }

        columns = [col[0] for col in columns_info[table_name]]
        display_cols_for_tree = [col[0] for col in columns_info[table_name]]
        display_headings_for_tree = [col[1] for col in columns_info[table_name]]

        self.tree["columns"] = display_cols_for_tree
        self.tree.column("#0", width=0, stretch=tk.NO)

        for col, display_name in zip(display_cols_for_tree, display_headings_for_tree):
            self.tree.column(col, anchor=tk.W, width=100)
            self.tree.heading(col, text=display_name, anchor=tk.W)

        try:
            query = f"SELECT {', '.join(columns)} FROM {table_name}"
            params = []

            if search_query:
                search_conditions = []
                text_columns = []
                for col_name, _ in columns_info[table_name]:
                    if not col_name.startswith('id_') and not col_name.endswith('_stock'):
                        text_columns.append(col_name)

                for col in text_columns:
                    search_conditions.append(f"{col} LIKE ?")
                    params.append(f"%{search_query}%")

                if search_conditions:
                    query += " WHERE " + " OR ".join(search_conditions)

            self.cursor.execute(query, params)
            rows = self.cursor.fetchall()

            for row in rows:
                self.tree.insert("", tk.END, values=row)

        except sqlite3.Error as e:
            messagebox.showerror("Erreur Base de Données", f"Erreur lors du chargement des données: {e}")
        except Exception as e:
            messagebox.showerror("Erreur", f"Une erreur inattendue est survenue: {e}")
            traceback.print_exc()

    def filter_treeview(self, table_name):
        """Filters the Treeview content based on the search entry."""
        search_query = self.search_entry.get()
        self.load_data_into_treeview(table_name, search_query)

    def on_tree_select(self, event):
        """Handles selection of an item in the Treeview."""
        selected_item = self.tree.focus()
        if not selected_item:
            return
        
        # Show agent details if in agents management
        if self.current_table == "agents":
            item_values = self.tree.item(selected_item, 'values')
            if item_values:
                agent_id = item_values[0]
                self.show_agent_details(agent_id)

    def show_agent_details(self, agent_id):
        """Displays agent details in a popup window."""
        detail_window = tk.Toplevel(self.root)
        detail_window.title("Détails de l'Agent")
        detail_window.geometry("400x500")
        detail_window.transient(self.root)
        detail_window.grab_set()
        
        try:
            self.cursor.execute("SELECT * FROM agents WHERE id_agent = ?", (agent_id,))
            agent = self.cursor.fetchone()
            
            if not agent:
                messagebox.showwarning("Erreur", "Agent non trouvé")
                detail_window.destroy()
                return
                
            # Photo display
            photo_frame = ttk.Frame(detail_window)
            photo_frame.pack(pady=10)
            
            photo_label = ttk.Label(photo_frame)
            photo_label.pack()
            self._display_image_from_base64(agent[7], photo_label, size=(150, 150))
            
            # Details frame
            details_frame = ttk.LabelFrame(detail_window, text="Informations de l'Agent", padding="10")
            details_frame.pack(fill='x', padx=10, pady=5)
            
            fields = [
                ("Matricule", agent[1]),
                ("Nom Complet", agent[2]),
                ("Contact", agent[3]),
                ("Adresse", agent[4]),
                ("Qualifications", agent[5]),
                ("Statut", agent[6]),
                ("Type Agent", agent[8])  # Nouveau champ
            ]
            
            for i, (label, value) in enumerate(fields):
                row_frame = ttk.Frame(details_frame)
                row_frame.pack(fill='x', pady=2)
                
                ttk.Label(row_frame, text=f"{label}:", width=15, anchor='e', font=('Arial', 9, 'bold')).pack(side='left', padx=5)
                ttk.Label(row_frame, text=value, font=('Arial', 9)).pack(side='left', padx=5)
                
        except sqlite3.Error as e:
            messagebox.showerror("Erreur DB", f"Erreur lors du chargement des détails: {e}")
            detail_window.destroy()

    def open_add_edit_form(self, table_name, is_edit=False):
        """
        Opens a form for adding new data or editing existing data.
        The form adapts dynamically based on the table name.
        """
        form_window = tk.Toplevel(self.root)
        form_window.title(f"{'Modifier' if is_edit else 'Ajouter'} un(e) {table_name.replace('_', ' ').capitalize()}")
        form_window.transient(self.root)
        form_window.grab_set()
        form_window.focus_set()
        form_window.resizable(False, False)
        form_window.configure(background='#F8F9FA')

        selected_item_values = None
        all_column_names = []
        
        full_columns_info = {
            "utilisateurs": [("id_utilisateur", "ID"), ("nom", "Nom"), ("email", "Email"), ("role", "Rôle")],
            "agents": [("id_agent", "ID"), ("matricule", "Matricule"), ("nom_complet", "Nom Complet"), ("contact", "Contact"), ("adresse", "Adresse"), ("qualifications", "Qualifications"), ("statut", "Statut"), ("photo_data", "Photo Data"), ("type_agent", "Type Agent")],
            "clients": [("id_client", "ID"), ("nom_client", "Nom Client"), ("contact", "Contact"), ("adresse", "Adresse"), ("type_activite", "Type d'Activité")],
            "sites_gardiennage": [("id_site", "ID"), ("nom_site", "Nom Site"), ("adresse", "Adresse"), ("type_site", "Type Site"), ("details_acces", "Détails Accès"), ("id_client", "ID Client")],
            "affectations": [("id_affectation", "ID"), ("id_agent", "ID Agent"), ("id_site", "ID Site"), ("date_debut", "Date Début"), ("date_fin", "Date Fin"), ("heure_debut", "Heure Début"), ("heure_fin", "Heure Fin"), ("notes", "Notes"), ("statut", "Statut")],
            "incidents": [("id_incident", "ID"), ("id_site", "ID Site"), ("date_incident", "Date Incident"), ("type_incident", "Type"), ("description", "Description"), ("gravite", "Gravité"), ("id_agent_rapporteur", "Agent Rapporteur"), ("statut", "Statut")],
            "equipements": [("id_equipement", "ID"), ("nom_equipement", "Nom Équipement"), ("type_equipement", "Type"), ("quantite_stock", "Quantité Stock"), ("description", "Description")],
            "affectation_equipement": [("id_affectation_equipement", "ID"), ("id_equipement", "ID Équipement"), ("id_agent", "ID Agent"), ("id_site", "ID Site"), ("date_affectation", "Date Affectation"), ("date_retour", "Date Retour"), ("notes", "Notes")],
            "rapports_journaliers": [("id_rapport", "ID"), ("id_agent", "ID Agent"), ("id_site", "ID Site"), ("date_rapport", "Date Rapport"), ("heure_debut", "Heure Début"), ("heure_fin", "Heure Fin"), ("activites_effectuees", "Activités"), ("observations", "Observations"), ("id_superviseur", "ID Superviseur")]
        }.get(table_name, [])
        
        all_column_names = [col[0] for col in full_columns_info]
        
        if is_edit:
            selected_item = self.tree.focus()
            if not selected_item:
                messagebox.showwarning("Sélection requise", "Veuillez sélectionner un élément à modifier.")
                form_window.destroy()
                return
                
            item_values = self.tree.item(selected_item, 'values')
            if not item_values:
                form_window.destroy()
                return
                
            item_id = item_values[0]
            pk_column = full_columns_info[0][0]

            self.cursor.execute(f"SELECT {', '.join(all_column_names)} FROM {table_name} WHERE {pk_column} = ?", (item_id,))
            selected_item_values = self.cursor.fetchone()

            if not selected_item_values:
                messagebox.showwarning("Erreur", "Impossible de récupérer les données de l'élément sélectionné.")
                form_window.destroy()
                return

        # Define fields for each table
        fields_config = {
            "utilisateurs": [
                ("Nom", "nom", "entry", True),
                ("Email", "email", "entry", True),
                ("Mot de passe", "mot_de_passe", "entry", True, {"show": "*"}),
                ("Rôle", "role", "dropdown", True, ["admin", "manager", "agent_superviseur"])
            ],
            "agents": [
                ("Matricule", "matricule", "entry", True),
                ("Nom Complet", "nom_complet", "entry", True),
                ("Contact", "contact", "entry", False),
                ("Adresse", "adresse", "entry", False),
                ("Qualifications", "qualifications", "entry", False),
                ("Statut", "statut", "dropdown", True, ["Actif", "Inactif", "En congé"]),
                ("Type Agent", "type_agent", "dropdown", True, ["Agent de terrain", "Agent superviseur"]),
                ("Photo", "photo_data", "image_upload_base64", False)
            ],
            "clients": [
                ("Nom Client", "nom_client", "entry", True),
                ("Contact", "contact", "entry", False),
                ("Adresse", "adresse", "entry", False),
                ("Type d'Activité", "type_activite", "dropdown", False, ["Résidentiel", "Commercial", "Industriel", "Autre"])
            ],
            "sites_gardiennage": [
                ("Nom Site", "nom_site", "entry", True),
                ("Adresse", "adresse", "entry", True),
                ("Type Site", "type_site", "dropdown", False, ["Résidence", "Bureau", "Usine", "Magasin", "Entrepôt", "Autre"]),
                ("Détails Accès", "details_acces", "entry", False),
                ("Client", "id_client", "dropdown_db", True, "clients", "nom_client", "id_client")
            ],
            "affectations": [
                ("Agent", "id_agent", "dropdown_db", True, "agents", "nom_complet", "id_agent"),
                ("Site", "id_site", "dropdown_db", True, "sites_gardiennage", "nom_site", "id_site"),
                ("Date Début (YYYY-MM-DD)", "date_debut", "entry", True),
                ("Date Fin (YYYY-MM-DD)", "date_fin", "entry", True),
                ("Heure Début (HH:MM)", "heure_debut", "entry", True),
                ("Heure Fin (HH:MM)", "heure_fin", "entry", True),
                ("Notes", "notes", "entry", False),
                ("Statut", "statut", "dropdown", True, ["Planifie", "En cours", "Termine", "Annule"])
            ],
            "incidents": [
                ("Site", "id_site", "dropdown_db", True, "sites_gardiennage", "nom_site", "id_site"),
                ("Date Incident (YYYY-MM-DD HH:MM:SS)", "date_incident", "entry", True),
                ("Type Incident", "type_incident", "dropdown", True, ["Vol", "Vandalisme", "Agression", "Intrusion", "Feu", "Autre"]),
                ("Description", "description", "entry", True),
                ("Gravité", "gravite", "dropdown", False, ["Faible", "Moyenne", "Haute", "Critique"]),
                ("Agent Rapporteur", "id_agent_rapporteur", "dropdown_db_optional", False, "agents", "nom_complet", "id_agent"),
                ("Statut", "statut", "dropdown", True, ["Ouvert", "En cours", "Ferme"])
            ],
            "equipements": [
                ("Nom Équipement", "nom_equipement", "entry", True),
                ("Type Équipement", "type_equipement", "dropdown", False, ["Radio", "Tenue", "Bottes", "Lampe torche", "Caméra", "Véhicule", "Autre"]),
                ("Quantité en Stock", "quantite_stock", "entry", True),
                ("Description", "description", "entry", False)
            ],
            "affectation_equipement": [
                ("Équipement", "id_equipement", "dropdown_db", True, "equipements", "nom_equipement", "id_equipement"),
                ("Agent (optionnel)", "id_agent", "dropdown_db_optional", False, "agents", "nom_complet", "id_agent"),
                ("Site (optionnel)", "id_site", "dropdown_db_optional", False, "sites_gardiennage", "nom_site", "id_site"),
                ("Date Affectation (YYYY-MM-DD HH:MM:SS)", "date_affectation", "entry", True),
                ("Date Retour (YYYY-MM-DD HH:MM:SS)", "date_retour", "entry", False),
                ("Notes", "notes", "entry", False)
            ],
            "rapports_journaliers": [
                ("Agent", "id_agent", "dropdown_db", True, "agents", "nom_complet", "id_agent"),
                ("Site", "id_site", "dropdown_db", True, "sites_gardiennage", "nom_site", "id_site"),
                ("Date Rapport (YYYY-MM-DD)", "date_rapport", "entry", True),
                ("Heure Début (HH:MM)", "heure_debut", "entry", True),
                ("Heure Fin (HH:MM)", "heure_fin", "entry", True),
                ("Activités Effectuées", "activites_effectuees", "entry", True),
                ("Observations", "observations", "entry", False)
            ]
        }

        form_fields = fields_config.get(table_name, [])
        entries = {}

        form_frame = ttk.Frame(form_window, padding="15", style='TFrame')
        form_frame.pack(fill='both', expand=True)

        # Populate form fields
        for i, field_info in enumerate(form_fields):
            label_text = field_info[0]
            column_name = field_info[1]
            widget_type = field_info[2]
            is_required = field_info[3]
            options = field_info[4:]

            label_display_text = f"{label_text}:"
            if is_required:
                label_display_text += " *"
            ttk.Label(form_frame, text=label_display_text, style='TLabel').grid(row=i, column=0, sticky='w', pady=2, padx=5)

            if widget_type == "entry":
                entry_widget = ttk.Entry(form_frame, width=40, font=('Arial', 10), **options[0] if options else {})
                entry_widget.grid(row=i, column=1, sticky='ew', pady=2, padx=5)
                entries[column_name] = entry_widget
            elif widget_type == "dropdown":
                var = tk.StringVar(form_frame)
                dropdown_options = options[0]
                combobox = ttk.Combobox(form_frame, textvariable=var, values=dropdown_options, state="readonly", width=37, font=('Arial', 10))
                combobox.grid(row=i, column=1, sticky='ew', pady=2, padx=5)
                entries[column_name] = var
                if dropdown_options:
                    combobox.set(dropdown_options[0])
            elif widget_type in ["dropdown_db", "dropdown_db_optional"]:
                var = tk.StringVar(form_frame)
                db_table = options[0]
                display_col = options[1]
                value_col = options[2]
                
                try:
                    self.cursor.execute(f"SELECT {value_col}, {display_col} FROM {db_table}")
                    db_items = self.cursor.fetchall()
                    
                    display_values = [item[1] for item in db_items]
                    value_map = {item[1]: item[0] for item in db_items}
                    
                    if widget_type == "dropdown_db_optional":
                        display_values.insert(0, "N/A")
                        value_map["N/A"] = None
                        
                    combobox = ttk.Combobox(form_frame, textvariable=var, values=display_values, state="readonly", width=37, font=('Arial', 10))
                    combobox.grid(row=i, column=1, sticky='ew', pady=2, padx=5)
                    entries[column_name] = (var, value_map)
                    
                    if display_values:
                        combobox.set(display_values[0])
                    else:
                        combobox.set("Aucune donnée disponible")
                        combobox.config(state="disabled")
                except sqlite3.Error as e:
                    messagebox.showerror("Erreur DB", f"Erreur de chargement des données pour le champ {label_text}: {e}")
                    combobox = ttk.Entry(form_frame, width=40, font=('Arial', 10), state='disabled')
                    combobox.grid(row=i, column=1, sticky='ew', pady=2, padx=5)
                    entries[column_name] = None
            elif widget_type == "image_upload_base64":
                image_frame = ttk.Frame(form_frame, style='TFrame')
                image_frame.grid(row=i, column=1, sticky='ew', pady=2, padx=5)

                image_var = tk.StringVar(form_window)
                image_label = ttk.Label(image_frame, style='TLabel', relief='solid', borderwidth=1)
                image_label.pack(side='left', padx=5, pady=5)
                
                select_button = ttk.Button(image_frame, text="Sélectionner une photo", command=lambda v=image_var, l=image_label: self.select_agent_photo(v, l), style='TButton')
                select_button.pack(side='left', padx=5, pady=5)
                
                entries[column_name] = (image_var, image_label)

        # Populate form for editing
        if is_edit and selected_item_values:
            self.editing_item_id = selected_item_values[0]
            self.editing_pk_column = full_columns_info[0][0]

            for j, field_info in enumerate(form_fields):
                column_name = field_info[1]
                widget_type = field_info[2]
                
                try:
                    value_index = all_column_names.index(column_name)
                    value_to_set = selected_item_values[value_index]
                except ValueError:
                    continue

                if column_name in entries:
                    if widget_type == "entry":
                        entries[column_name].delete(0, tk.END)
                        entries[column_name].insert(0, value_to_set)
                    elif widget_type == "dropdown":
                        entries[column_name].set(value_to_set)
                    elif widget_type in ["dropdown_db", "dropdown_db_optional"]:
                        var, value_map = entries[column_name]
                        display_value_found = "N/A" if widget_type == "dropdown_db_optional" and value_to_set is None else ""
                        for display, val_id in value_map.items():
                            if val_id == value_to_set:
                                display_value_found = display
                                break
                        var.set(display_value_found)
                    elif widget_type == "image_upload_base64":
                        image_var, image_label = entries[column_name]
                        image_var.set(value_to_set if value_to_set else "")
                        self._display_image_from_base64(value_to_set, image_label)
                    
                    if column_name == "mot_de_passe":
                        entries[column_name].delete(0, tk.END)
        else:
            for field_info in form_fields:
                column_name = field_info[1]
                widget_type = field_info[2]
                if widget_type == "image_upload_base64" and column_name in entries:
                    image_var, image_label = entries[column_name]
                    image_var.set("")
                    self._display_image_from_base64(None, image_label)

        # Save and Cancel buttons
        button_row = len(form_fields)
        save_button = ttk.Button(form_frame, text="Enregistrer", command=lambda: self.save_form_data(form_window, table_name, entries, is_edit), style='TButton')
        save_button.grid(row=button_row, column=0, pady=10, padx=5, sticky='e')

        cancel_button = ttk.Button(form_frame, text="Annuler", command=form_window.destroy, style='TButton')
        cancel_button.grid(row=button_row, column=1, pady=10, padx=5, sticky='w')
        form_frame.grid_columnconfigure(0, weight=1)
        form_frame.grid_columnconfigure(1, weight=1)

    def save_form_data(self, form_window, table_name, entries, is_edit):
        """
        Saves data from the form to the database.
        Handles both adding new records and updating existing ones.
        Includes validation for required fields.
        """
        data = {}
        errors = []
        
        fields_config_for_validation = {
            "utilisateurs": [
                ("Nom", "nom", "entry", True),
                ("Email", "email", "entry", True),
                ("Mot de passe", "mot_de_passe", "entry", True, {"show": "*"}),
                ("Rôle", "role", "dropdown", True, ["admin", "manager", "agent_superviseur"])
            ],
            "agents": [
                ("Matricule", "matricule", "entry", True),
                ("Nom Complet", "nom_complet", "entry", True),
                ("Contact", "contact", "entry", False),
                ("Adresse", "adresse", "entry", False),
                ("Qualifications", "qualifications", "entry", False),
                ("Statut", "statut", "dropdown", True, ["Actif", "Inactif", "En congé"]),
                ("Type Agent", "type_agent", "dropdown", True, ["Agent de terrain", "Agent superviseur"]),
                ("Photo", "photo_data", "image_upload_base64", False)
            ],
            "clients": [
                ("Nom Client", "nom_client", "entry", True),
                ("Contact", "contact", "entry", False),
                ("Adresse", "adresse", "entry", False),
                ("Type d'Activité", "type_activite", "dropdown", False, ["Résidentiel", "Commercial", "Industriel", "Autre"])
            ],
            "sites_gardiennage": [
                ("Nom Site", "nom_site", "entry", True),
                ("Adresse", "adresse", "entry", True),
                ("Type Site", "type_site", "dropdown", False, ["Résidence", "Bureau", "Usine", "Magasin", "Entrepôt", "Autre"]),
                ("Détails Accès", "details_acces", "entry", False),
                ("Client", "id_client", "dropdown_db", True, "clients", "nom_client", "id_client")
            ],
            "affectations": [
                ("Agent", "id_agent", "dropdown_db", True, "agents", "nom_complet", "id_agent"),
                ("Site", "id_site", "dropdown_db", True, "sites_gardiennage", "nom_site", "id_site"),
                ("Date Début (YYYY-MM-DD)", "date_debut", "entry", True),
                ("Date Fin (YYYY-MM-DD)", "date_fin", "entry", True),
                ("Heure Début (HH:MM)", "heure_debut", "entry", True),
                ("Heure Fin (HH:MM)", "heure_fin", "entry", True),
                ("Notes", "notes", "entry", False),
                ("Statut", "statut", "dropdown", True, ["Planifie", "En cours", "Termine", "Annule"])
            ],
            "incidents": [
                ("Site", "id_site", "dropdown_db", True, "sites_gardiennage", "nom_site", "id_site"),
                ("Date Incident (YYYY-MM-DD HH:MM:SS)", "date_incident", "entry", True),
                ("Type Incident", "type_incident", "dropdown", True, ["Vol", "Vandalisme", "Agression", "Intrusion", "Feu", "Autre"]),
                ("Description", "description", "entry", True),
                ("Gravité", "gravite", "dropdown", False, ["Faible", "Moyenne", "Haute", "Critique"]),
                ("Agent Rapporteur", "id_agent_rapporteur", "dropdown_db_optional", False, "agents", "nom_complet", "id_agent"),
                ("Statut", "statut", "dropdown", True, ["Ouvert", "En cours", "Ferme"])
            ],
            "equipements": [
                ("Nom Équipement", "nom_equipement", "entry", True),
                ("Type Équipement", "type_equipement", "dropdown", False, ["Radio", "Tenue", "Bottes", "Lampe torche", "Caméra", "Véhicule", "Autre"]),
                ("Quantité en Stock", "quantite_stock", "entry", True),
                ("Description", "description", "entry", False)
            ],
            "affectation_equipement": [
                ("Équipement", "id_equipement", "dropdown_db", True, "equipements", "nom_equipement", "id_equipement"),
                ("Agent (optionnel)", "id_agent", "dropdown_db_optional", False, "agents", "nom_complet", "id_agent"),
                ("Site (optionnel)", "id_site", "dropdown_db_optional", False, "sites_gardiennage", "nom_site", "id_site"),
                ("Date Affectation (YYYY-MM-DD HH:MM:SS)", "date_affectation", "entry", True),
                ("Date Retour (YYYY-MM-DD HH:MM:SS)", "date_retour", "entry", False),
                ("Notes", "notes", "entry", False)
            ],
            "rapports_journaliers": [
                ("Agent", "id_agent", "dropdown_db", True, "agents", "nom_complet", "id_agent"),
                ("Site", "id_site", "dropdown_db", True, "sites_gardiennage", "nom_site", "id_site"),
                ("Date Rapport (YYYY-MM-DD)", "date_rapport", "entry", True),
                ("Heure Début (HH:MM)", "heure_debut", "entry", True),
                ("Heure Fin (HH:MM)", "heure_fin", "entry", True),
                ("Activités Effectuées", "activites_effectuees", "entry", True),
                ("Observations", "observations", "entry", False)
            ]
        }
        
        current_table_fields = fields_config_for_validation.get(table_name, [])

        # Collect data and perform initial validation
        for field_info in current_table_fields:
            label_text = field_info[0]
            column_name = field_info[1]
            widget_type = field_info[2]
            is_required = field_info[3]
            
            if column_name not in entries:
                if is_required:
                    errors.append(f"Le champ '{label_text}' est obligatoire mais n'a pas pu être initialisé correctement.")
                continue

            value = None
            display_val = None

            if widget_type == "entry":
                value = entries[column_name].get().strip()
                if is_required and not value:
                    errors.append(f"Le champ '{label_text}' est obligatoire.")
            elif widget_type == "dropdown":
                value = entries[column_name].get()
                if is_required and not value:
                    errors.append(f"Le champ '{label_text}' est obligatoire.")
            elif widget_type in ["dropdown_db", "dropdown_db_optional"]:
                var, value_map = entries[column_name]
                display_val = var.get()
                value = value_map.get(display_val)
                if is_required and (value is None or display_val == "Aucune donnée disponible"):
                    errors.append(f"Le champ '{label_text}' est obligatoire.")
                if display_val == "N/A":
                    value = None
            elif widget_type == "image_upload_base64":
                image_var, _ = entries[column_name]
                value = image_var.get()
            
            data[column_name] = value

        # Specific validation for utilisateurs
        if table_name == "utilisateurs" and data["role"] in ["manager", "agent_superviseur"]:
            # Check if the username corresponds to a supervisor agent
            self.cursor.execute("SELECT id_agent, type_agent FROM agents WHERE nom_complet = ? AND type_agent = 'Agent superviseur'", (data["nom"],))
            agent_data = self.cursor.fetchone()
            
            if not agent_data:
                errors.append("Le nom d'utilisateur doit correspondre à un agent superviseur existant.")
        
        # Specific validation for affectation_equipement
        if table_name == "affectation_equipement":
            agent_id = data.get("id_agent")
            site_id = data.get("id_site")
            if (agent_id is not None and site_id is not None) or \
               (agent_id is None and site_id is None):
                errors.append("Veuillez affecter l'équipement à un agent OU à un site, pas les deux, ni aucun.")

        # Show errors if any
        if errors:
            messagebox.showerror("Erreur de saisie", "\n".join(errors))
            return

        # Get column names for DB operations
        column_names_for_db = [col[1] for col in current_table_fields]
        
        try:
            if is_edit:
                if table_name == "utilisateurs" and "mot_de_passe" in data and not data["mot_de_passe"]:
                    del data["mot_de_passe"]
                    column_names_for_db.remove("mot_de_passe")
                
                pk_column = self.editing_pk_column
                
                set_clauses = [f"{col} = ?" for col in column_names_for_db]
                query = f"UPDATE {table_name} SET {', '.join(set_clauses)} WHERE {pk_column} = ?"
                params = [data[col] for col in column_names_for_db]
                params.append(self.editing_item_id)
                self.cursor.execute(query, params)
                messagebox.showinfo("Succès", "Élément modifié avec succès.")
            else:
                if table_name == "utilisateurs" and "mot_de_passe" in data:
                    data["mot_de_passe"] = bcrypt.hashpw(data["mot_de_passe"].encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                
                # For reports, add the supervisor ID if current user is a supervisor
                if table_name == "rapports_journaliers" and self.current_user_role == "agent_superviseur":
                    column_names_for_db.append("id_superviseur")
                    data["id_superviseur"] = self.current_agent_id
                
                columns = ', '.join(column_names_for_db)
                placeholders = ', '.join(['?'] * len(column_names_for_db))
                query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
                params = [data[col] for col in column_names_for_db]
                self.cursor.execute(query, params)
                messagebox.showinfo("Succès", "Élément ajouté avec succès.")

            self.conn.commit()
            form_window.destroy()
            self.load_data_into_treeview(table_name)
        except sqlite3.IntegrityError as e:
            messagebox.showerror("Erreur de Données", f"Violation d'intégrité (doublon ou clé étrangère manquante): {e}")
        except sqlite3.Error as e:
            messagebox.showerror("Erreur Base de Données", f"Erreur lors de l'enregistrement: {e}")
        except Exception as e:
            messagebox.showerror("Erreur", f"Une erreur inattendue est survenue: {e}")
            traceback.print_exc()

    def delete_selected_item(self, table_name):
        """Deletes the selected item from the specified table."""
        selected_item = self.tree.focus()
        if not selected_item:
            messagebox.showwarning("Sélection requise", "Veuillez sélectionner un élément à supprimer.")
            return

        confirm = messagebox.askyesno("Confirmer la suppression", "Êtes-vous sûr de vouloir supprimer cet élément ?")
        if not confirm:
            return

        try:
            item_values = self.tree.item(selected_item, 'values')
            if not item_values:
                return
            item_id = item_values[0]

            pk_column = self.pk_columns.get(table_name)
            if not pk_column:
                messagebox.showerror("Erreur", f"Impossible de déterminer la clé primaire pour la table {table_name}.")
                return

            # Check if the item can be deleted (e.g., not referenced elsewhere)
            if table_name == "clients":
                self.cursor.execute("SELECT COUNT(*) FROM sites_gardiennage WHERE id_client = ?", (item_id,))
                if self.cursor.fetchone()[0] > 0:
                    messagebox.showerror("Erreur", "Impossible de supprimer ce client car il a des sites associés.")
                    return
            
            self.cursor.execute(f"DELETE FROM {table_name} WHERE {pk_column} = ?", (item_id,))
            self.conn.commit()
            messagebox.showinfo("Succès", "Élément supprimé avec succès.")
            self.load_data_into_treeview(table_name)
        except sqlite3.Error as e:
            messagebox.showerror("Erreur Base de Données", f"Erreur lors de la suppression: {e}")
        except Exception as e:
            messagebox.showerror("Erreur", f"Une erreur inattendue est survenue: {e}")
            traceback.print_exc()

    def show_reports_frame(self):
        """Displays the reports and statistics interface."""
        self.clear_content_frame()
        reports_frame = ttk.Frame(self.content_frame, style='TFrame', padding="20")
        reports_frame.pack(expand=True, fill='both')

        ttk.Label(reports_frame, text="Rapports et Statistiques", font=('Arial', 20, 'bold'), foreground='#007BFF').pack(pady=(0, 15))

        report_types = [
            ("Agents par Statut", self.generate_agents_by_status_report),
            ("Incidents par Type", self.generate_incidents_by_type_report),
            ("Affectations Actuelles", self.generate_current_assignments_report),
            ("Stock d'Équipements", self.generate_equipment_stock_report)
        ]

        for text, command in report_types:
            ttk.Button(reports_frame, text=text, command=command, style='TButton').pack(fill='x', pady=5, padx=50)

        self.report_output_frame = ttk.LabelFrame(reports_frame, text="Résultats du Rapport", style='TLabelframe', padding="15")
        self.report_output_frame.pack(fill='both', expand=True, pady=20)

        ttk.Label(self.report_output_frame, text="Sélectionnez un type de rapport pour afficher les résultats.").pack(pady=20)

    def clear_report_output_frame(self):
        """Clears the report output area."""
        for widget in self.report_output_frame.winfo_children():
            widget.destroy()

    def generate_agents_by_status_report(self):
        """Generates a report of agents grouped by their status."""
        self.clear_report_output_frame()
        ttk.Label(self.report_output_frame, text="Rapport : Agents par Statut", font=('Arial', 14, 'bold'), foreground='#007BFF').pack(pady=(0, 10))

        try:
            self.cursor.execute("SELECT statut, COUNT(*) FROM agents GROUP BY statut")
            results = self.cursor.fetchall()

            if not results:
                ttk.Label(self.report_output_frame, text="Aucun agent trouvé.").pack()
                return

            report_tree = ttk.Treeview(self.report_output_frame, columns=("Statut", "Nombre"), show="headings", style='Treeview')
            report_tree.heading("Statut", text="Statut")
            report_tree.heading("Nombre", text="Nombre d'Agents")
            report_tree.column("Statut", width=150, anchor=tk.W)
            report_tree.column("Nombre", width=150, anchor=tk.CENTER)
            report_tree.pack(fill='both', expand=True, padx=10, pady=10)

            for row in results:
                report_tree.insert("", tk.END, values=row)

        except sqlite3.Error as e:
            messagebox.showerror("Erreur DB", f"Erreur lors de la génération du rapport: {e}")
            ttk.Label(self.report_output_frame, text="Erreur lors de la génération du rapport.", foreground='red').pack()

    def generate_incidents_by_type_report(self):
        """Generates a report of incidents grouped by their type."""
        self.clear_report_output_frame()
        ttk.Label(self.report_output_frame, text="Rapport : Incidents par Type", font=('Arial', 14, 'bold'), foreground='#007BFF').pack(pady=(0, 10))

        try:
            self.cursor.execute("SELECT type_incident, COUNT(*) FROM incidents GROUP BY type_incident")
            results = self.cursor.fetchall()

            if not results:
                ttk.Label(self.report_output_frame, text="Aucun incident trouvé.").pack()
                return

            report_tree = ttk.Treeview(self.report_output_frame, columns=("Type Incident", "Nombre"), show="headings", style='Treeview')
            report_tree.heading("Type Incident", text="Type d'Incident")
            report_tree.heading("Nombre", text="Nombre d'Incidents")
            report_tree.column("Type Incident", width=200, anchor=tk.W)
            report_tree.column("Nombre", width=150, anchor=tk.CENTER)
            report_tree.pack(fill='both', expand=True, padx=10, pady=10)

            for row in results:
                report_tree.insert("", tk.END, values=row)

        except sqlite3.Error as e:
            messagebox.showerror("Erreur DB", f"Erreur lors de la génération du rapport: {e}")
            ttk.Label(self.report_output_frame, text="Erreur lors de la génération du rapport.", foreground='red').pack()

    def generate_current_assignments_report(self):
        """Generates a report of current agent assignments to sites."""
        self.clear_report_output_frame()
        ttk.Label(self.report_output_frame, text="Rapport : Affectations Actuelles", font=('Arial', 14, 'bold'), foreground='#007BFF').pack(pady=(0, 10))

        try:
            query = """
                SELECT
                    A.nom_complet AS Agent,
                    S.nom_site AS Site,
                    AFF.date_debut,
                    AFF.date_fin,
                    AFF.heure_debut,
                    AFF.heure_fin,
                    AFF.statut
                FROM affectations AS AFF
                JOIN agents AS A ON AFF.id_agent = A.id_agent
                JOIN sites_gardiennage AS S ON AFF.id_site = S.id_site
                WHERE AFF.statut = 'En cours' OR AFF.statut = 'Planifie'
                ORDER BY AFF.date_debut, AFF.heure_debut
            """
            self.cursor.execute(query)
            results = self.cursor.fetchall()

            if not results:
                ttk.Label(self.report_output_frame, text="Aucune affectation actuelle ou planifiée.").pack()
                return

            report_tree = ttk.Treeview(self.report_output_frame, columns=("Agent", "Site", "Date Début", "Date Fin", "Heure Début", "Heure Fin", "Statut"), show="headings", style='Treeview')
            report_tree.heading("Agent", text="Agent")
            report_tree.heading("Site", text="Site")
            report_tree.heading("Date Début", text="Date Début")
            report_tree.heading("Date Fin", text="Date Fin")
            report_tree.heading("Heure Début", text="Heure Début")
            report_tree.heading("Heure Fin", text="Heure Fin")
            report_tree.heading("Statut", text="Statut")

            report_tree.column("Agent", width=150, anchor=tk.W)
            report_tree.column("Site", width=150, anchor=tk.W)
            report_tree.column("Date Début", width=100, anchor=tk.CENTER)
            report_tree.column("Date Fin", width=100, anchor=tk.CENTER)
            report_tree.column("Heure Début", width=80, anchor=tk.CENTER)
            report_tree.column("Heure Fin", width=80, anchor=tk.CENTER)
            report_tree.column("Statut", width=80, anchor=tk.CENTER)
            report_tree.pack(fill='both', expand=True, padx=10, pady=10)

            for row in results:
                report_tree.insert("", tk.END, values=row)

        except sqlite3.Error as e:
            messagebox.showerror("Erreur DB", f"Erreur lors de la génération du rapport: {e}")
            ttk.Label(self.report_output_frame, text="Erreur lors de la génération du rapport.", foreground='red').pack()

    def generate_equipment_stock_report(self):
        """Generates a report of equipment stock levels."""
        self.clear_report_output_frame()
        ttk.Label(self.report_output_frame, text="Rapport : Stock d'Équipements", font=('Arial', 14, 'bold'), foreground='#007BFF').pack(pady=(0, 10))

        try:
            self.cursor.execute("SELECT nom_equipement, type_equipement, quantite_stock FROM equipements ORDER BY nom_equipement")
            results = self.cursor.fetchall()

            if not results:
                ttk.Label(self.report_output_frame, text="Aucun équipement en stock.").pack()
                return

            report_tree = ttk.Treeview(self.report_output_frame, columns=("Nom Équipement", "Type", "Quantité"), show="headings", style='Treeview')
            report_tree.heading("Nom Équipement", text="Nom de l'Équipement")
            report_tree.heading("Type", text="Type d'Équipement")
            report_tree.heading("Quantité", text="Quantité en Stock")
            report_tree.column("Nom Équipement", width=200, anchor=tk.W)
            report_tree.column("Type", width=150, anchor=tk.W)
            report_tree.column("Quantité", width=100, anchor=tk.CENTER)
            report_tree.pack(fill='both', expand=True, padx=10, pady=10)

            for row in results:
                report_tree.insert("", tk.END, values=row)

        except sqlite3.Error as e:
            messagebox.showerror("Erreur DB", f"Erreur lors de la génération du rapport: {e}")
            ttk.Label(self.report_output_frame, text="Erreur lors de la génération du rapport.", foreground='red').pack()


if __name__ == "__main__":
    root = tk.Tk()
    app = LavsecGuardApp(root)
    root.mainloop()
