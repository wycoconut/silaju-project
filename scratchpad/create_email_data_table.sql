-- Create the table structure matching the columns in your Excel file.
-- Note: 'id' is automatically created as the primary key.

CREATE TABLE public.email_data (
    -- The primary key to uniquely identify each row
    id SERIAL PRIMARY KEY, 
    
    -- The main text content from your Excel file
    headline TEXT NOT NULL,
    description TEXT NOT NULL,
    
    -- The binary labels (0 or 1)
    is_creative INTEGER NOT NULL DEFAULT 0,
    is_enthusiast INTEGER NOT NULL DEFAULT 0,
    is_business INTEGER NOT NULL DEFAULT 0,
    is_ecomm INTEGER NOT NULL DEFAULT 0,
    is_policy INTEGER NOT NULL DEFAULT 0,
    
    -- Optional: A timestamp of when the record was added
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

-- Optional but Recommended: Enable Row Level Security (RLS)
-- Since your FastAPI public API is reading this data, we need RLS off for public reads 
-- OR, more securely, create a policy that allows anonymous reads.

-- 1. Enable RLS on the new table
ALTER TABLE public.email_data ENABLE ROW LEVEL SECURITY;

-- 2. Create a policy allowing anonymous access to SELECT (read) data
CREATE POLICY "Allow public read access"
    ON public.email_data FOR SELECT
    USING ( true );

-- 3. Policy allowing anonymous access to INSERT (write) data (FIXED)
CREATE POLICY "Allow public insert"
    ON public.email_data FOR INSERT
    WITH CHECK ( true );

-- Note: The 'anon public' key only allows SELECT queries on tables where RLS is enabled 
-- and a SELECT policy allows 'true' (i.e., public reads).