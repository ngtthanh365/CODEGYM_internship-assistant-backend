
CREATE TABLE IF NOT EXISTS feedback (
    feedback_id BIGSERIAL PRIMARY KEY,

    request_id TEXT NOT NULL UNIQUE,

    question TEXT NOT NULL,

    answer TEXT,

    status TEXT NOT NULL DEFAULT 'processing'
        CHECK (
            status IN (
                'processing',
                'answered',
                'no_information',
                'error'
            )
        ),

    rating SMALLINT
        CHECK (rating IN (0, 1)),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index phục vụ thống kê
CREATE INDEX IF NOT EXISTS idx_feedback_status
ON feedback(status);

CREATE INDEX IF NOT EXISTS idx_feedback_created_at
ON feedback(created_at);

CREATE INDEX IF NOT EXISTS idx_feedback_rating
ON feedback(rating);
