-- Modèle physique de données (MPD) PostgreSQL, généré par : python -m app.db

CREATE TABLE aliment (
	id SERIAL NOT NULL, 
	source VARCHAR(10) NOT NULL, 
	source_id VARCHAR(20) NOT NULL, 
	name VARCHAR(300) NOT NULL, 
	name_search VARCHAR(300) NOT NULL, 
	brand VARCHAR(200), 
	groupe VARCHAR(120) NOT NULL, 
	kcal FLOAT NOT NULL, 
	protein_g FLOAT, 
	carbs_g FLOAT, 
	fat_g FLOAT, 
	sugars_g FLOAT, 
	fiber_g FLOAT, 
	sat_fat_g FLOAT, 
	salt_g FLOAT, 
	nutriscore VARCHAR(1), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_aliment_source UNIQUE (source, source_id), 
	CONSTRAINT ck_aliment_source CHECK (source in ('ciqual', 'off')), 
	CONSTRAINT ck_aliment_energie CHECK (kcal >= 0 and kcal <= 900)
);
CREATE INDEX ix_aliment_name_search ON aliment (name_search);

CREATE TABLE journal_prediction (
	id SERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	model_version VARCHAR(40) NOT NULL, 
	sex VARCHAR(1) NOT NULL, 
	age INTEGER NOT NULL, 
	weight_kg INTEGER NOT NULL, 
	height_cm INTEGER NOT NULL, 
	waist_cm INTEGER NOT NULL, 
	body_fat_pct FLOAT NOT NULL, 
	latency_ms FLOAT NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX ix_journal_prediction_created_at ON journal_prediction (created_at);

CREATE TABLE utilisateur (
	id SERIAL NOT NULL, 
	email VARCHAR(254) NOT NULL, 
	password_hash VARCHAR(200) NOT NULL, 
	role VARCHAR(10) NOT NULL, 
	health_consent_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	last_seen_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_utilisateur_role CHECK (role in ('user', 'admin'))
);
CREATE UNIQUE INDEX ix_utilisateur_email ON utilisateur (email);

CREATE TABLE entree_journal (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	food_id INTEGER, 
	day DATE NOT NULL, 
	label VARCHAR(300) NOT NULL, 
	quantity_g FLOAT NOT NULL, 
	kcal FLOAT NOT NULL, 
	protein_g FLOAT NOT NULL, 
	carbs_g FLOAT NOT NULL, 
	fat_g FLOAT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_journal_quantite CHECK (quantity_g > 0 and quantity_g <= 3000), 
	FOREIGN KEY(user_id) REFERENCES utilisateur (id) ON DELETE CASCADE, 
	FOREIGN KEY(food_id) REFERENCES aliment (id) ON DELETE SET NULL
);
CREATE INDEX ix_entree_journal_day ON entree_journal (day);
CREATE INDEX ix_journal_user_day ON entree_journal (user_id, day);

CREATE TABLE evenement_chat (
	id SERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	user_id INTEGER, 
	provider VARCHAR(20) NOT NULL, 
	latency_ms FLOAT NOT NULL, 
	prompt_tokens INTEGER NOT NULL, 
	completion_tokens INTEGER NOT NULL, 
	tools VARCHAR(200) NOT NULL, 
	fallback BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES utilisateur (id) ON DELETE SET NULL
);
CREATE INDEX ix_evenement_chat_created_at ON evenement_chat (created_at);

CREATE TABLE jeton_renouvellement (
	jti VARCHAR(32) NOT NULL, 
	user_id INTEGER NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	revoked BOOLEAN NOT NULL, 
	PRIMARY KEY (jti), 
	FOREIGN KEY(user_id) REFERENCES utilisateur (id) ON DELETE CASCADE
);
CREATE INDEX ix_jeton_renouvellement_user_id ON jeton_renouvellement (user_id);

CREATE TABLE mesure (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	day DATE NOT NULL, 
	weight_kg VARCHAR(80) NOT NULL, 
	waist_cm VARCHAR(80), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_mesure_jour UNIQUE (user_id, day), 
	FOREIGN KEY(user_id) REFERENCES utilisateur (id) ON DELETE CASCADE
);
CREATE INDEX ix_mesure_user_id ON mesure (user_id);

CREATE TABLE profil (
	user_id INTEGER NOT NULL, 
	sex VARCHAR(1) NOT NULL, 
	birth_year INTEGER NOT NULL, 
	height_cm VARCHAR(80) NOT NULL, 
	activity VARCHAR(12) NOT NULL, 
	goal VARCHAR(10) NOT NULL, 
	target_weight_kg VARCHAR(80), 
	antecedents VARCHAR(400), 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (user_id), 
	CONSTRAINT ck_profil_sexe CHECK (sex in ('F', 'M')), 
	CONSTRAINT ck_profil_activite CHECK (activity in ('sedentaire', 'peu_actif', 'actif', 'tres_actif')), 
	CONSTRAINT ck_profil_objectif CHECK (goal in ('perte', 'maintien', 'prise')), 
	FOREIGN KEY(user_id) REFERENCES utilisateur (id) ON DELETE CASCADE
);

